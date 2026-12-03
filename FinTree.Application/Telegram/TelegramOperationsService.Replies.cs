using System.Globalization;
using FinTree.Application.Exceptions;
using FinTree.Domain.Transactions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace FinTree.Application.Telegram;

/// <summary>
/// Ответ на сообщение с операцией словом "возврат" или "отмена".
/// Возврат - деньги за покупку вернулись: создаётся операция-возврат, прошлые месяцы не меняются.
/// Отмена - операция записана по ошибке: она удаляется, как кнопкой в приложении.
/// </summary>
public sealed partial class TelegramOperationsService
{
    private const string ReplyFormatMessage =
        "Не понял команду. Примеры: `возврат`, `возврат 1500`, `возврат 1500 05.12`, `возврат #2`, `отмена`, `отмена #2`.";

    private const string ReplyTargetNotFoundMessage =
        "Не нашёл операцию, на которую вы ответили. Ответьте на своё сообщение с операцией или на ответ бота о ней. " +
        "Операции из приложения и записанные раньше этой функции возвращаются и удаляются в приложении.";

    private const string OperationAlreadyDeletedMessage = "Эта операция уже удалена.";

    private static readonly string[] RefundKeywords = ["возврат"];
    private static readonly string[] CancelKeywords = ["отмена", "отменить", "удалить"];

    private static readonly string[] MonthNames =
    [
        "январь", "февраль", "март", "апрель", "май", "июнь",
        "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"
    ];

    private enum ReplyAction
    {
        Refund,
        Cancel
    }

    private sealed record ReplyCommand(ReplyAction Action, int? LineNumber, decimal? Amount, DateTime? OccurredAt);

    private sealed record LinkedOperation(
        Guid Id,
        int LineNumber,
        TransactionType Type,
        decimal Amount,
        string CurrencyCode,
        string AccountName,
        Guid? CategoryId,
        DateTime OccurredAt);

    /// <summary>
    /// Обрабатывает ответ на сообщение. null - текст не команда ответа: его нужно разобрать
    /// как обычные операции (например, ответом прислали новую трату).
    /// </summary>
    public async Task<TelegramResponse?> TryProcessReplyCommandAsync(
        long telegramUserId,
        TelegramMessageRef source,
        int repliedMessageId,
        string text,
        CancellationToken ct)
    {
        if (!TryParseReplyKeyword(text, out var action, out var arguments))
            return null;

        if (!TryParseReplyArguments(action, arguments, DateTime.UtcNow, out var command))
            return new TelegramResponse(ReplyFormatMessage, TelegramTextFormat.Markdown);

        var user = await GetUserContextAsync(telegramUserId, ct);
        if (user is null)
            return BuildUserNotFoundResponse();

        if (!HasActiveSubscription(user.SubscriptionExpiresAtUtc))
            return new TelegramResponse(SubscriptionRequiredMessage);

        var links = await context.TelegramMessageLinks
            .AsNoTracking()
            .Where(l => l.UserId == user.UserId && l.ChatId == source.ChatId && l.MessageId == repliedMessageId)
            .Select(l => new { l.TransactionId, l.LineNumber })
            .ToListAsync(ct);

        if (links.Count == 0)
            return new TelegramResponse(ReplyTargetNotFoundMessage);

        var transactionIds = links.Select(l => l.TransactionId).ToList();
        var operations = await context.Transactions
            .AsNoTracking()
            .Where(t => transactionIds.Contains(t.Id))
            .Select(t => new
            {
                t.Id,
                t.Type,
                t.Money.Amount,
                t.Money.CurrencyCode,
                AccountName = t.Account.Name,
                t.CategoryId,
                t.OccurredAt
            })
            .ToListAsync(ct);

        var linkedOperations = links
            .Join(operations, l => l.TransactionId, o => o.Id, (l, o) => new LinkedOperation(
                o.Id, l.LineNumber, o.Type, o.Amount, o.CurrencyCode, o.AccountName, o.CategoryId, o.OccurredAt))
            .OrderBy(o => o.LineNumber)
            .ToList();

        LinkedOperation? target;
        if (command.LineNumber is { } lineNumber)
        {
            if (links.All(l => l.LineNumber != lineNumber))
                return new TelegramResponse($"В этом сообщении нет строки {lineNumber}.");

            target = linkedOperations.FirstOrDefault(o => o.LineNumber == lineNumber);
        }
        else if (linkedOperations.Count <= 1)
        {
            // Остальные строки сообщения уже удалены: номер строки не нужен.
            target = linkedOperations.FirstOrDefault();
        }
        else
        {
            return await BuildChooseLineResponseAsync(user.UserId, action, linkedOperations, ct);
        }

        if (target is null)
            return new TelegramResponse(OperationAlreadyDeletedMessage);

        var categoryName = await LoadCategoryNameAsync(user.UserId, target.CategoryId, ct);

        try
        {
            return action == ReplyAction.Refund
                ? await RefundAsync(user.UserId, source, target, categoryName, command, ct)
                : await CancelAsync(user.UserId, target, categoryName, ct);
        }
        catch (NotFoundException)
        {
            return new TelegramResponse(OperationAlreadyDeletedMessage);
        }
        catch (Exception ex) when (ex is DomainValidationException or ConflictException or InvalidOperationException
                                       or ForbiddenException)
        {
            return new TelegramResponse($"❌ {ex.Message}");
        }
        catch (Exception ex)
        {
            // Возврат и связь с сообщением пишутся одной транзакцией: при сбое не сохранилось ничего,
            // и повтор команды не создаст второй возврат.
            logger.LogError(ex, "Ошибка при обработке ответа {Action} в Telegram", action);
            return new TelegramResponse(SaveFailedMessage);
        }
    }

    /// <summary>
    /// Привязывает ответ бота к тем же операциям, что и сообщение пользователя:
    /// "возврат" или "отмена" можно прислать ответом и на него.
    /// </summary>
    public async Task LinkBotReplyAsync(TelegramMessageRef userMessage, int botMessageId, CancellationToken ct)
    {
        // Id = 0 у отложенного Telegram сообщения: привязывать не к чему.
        if (botMessageId <= 0)
            return;

        var links = await context.TelegramMessageLinks
            .AsNoTracking()
            .Where(l => l.ChatId == userMessage.ChatId && l.MessageId == userMessage.MessageId)
            .ToListAsync(ct);

        if (links.Count == 0)
            return;

        foreach (var link in links)
        {
            context.TelegramMessageLinks.Add(new TelegramMessageLink(
                link.UserId, userMessage.ChatId, botMessageId, link.TransactionId, link.LineNumber));
        }

        await context.SaveChangesAsync(ct);
    }

    private async Task<TelegramResponse> RefundAsync(
        Guid userId,
        TelegramMessageRef source,
        LinkedOperation target,
        string categoryName,
        ReplyCommand command,
        CancellationToken ct)
    {
        if (target.Type != TransactionType.Expense)
            return new TelegramResponse("❌ Возврат оформляется только для расхода.");

        // Одна транзакция на возврат и его связь с сообщением: если связь не запишется, откатится и возврат.
        // Иначе бот промолчит, пользователь повторит команду и получит второй возврат.
        await using var dbTransaction = await context.BeginTransactionAsync(ct);

        var result = await transactionsService.RefundAsync(
            userId, target.Id, command.Amount, command.OccurredAt ?? DateTime.UtcNow, ct);

        // Сообщение "возврат" ведёт к самому возврату: ответ "отмена" на него удалит возврат, а не покупку.
        context.TelegramMessageLinks.Add(new TelegramMessageLink(
            userId, source.ChatId, source.MessageId, result.RefundId, lineNumber: 1));
        await context.SaveChangesAsync(ct);
        await dbTransaction.CommitAsync(ct);

        var sameMonth = result.PurchaseOccurredAtUtc.Year == result.RefundOccurredAtUtc.Year &&
                        result.PurchaseOccurredAtUtc.Month == result.RefundOccurredAtUtc.Month;
        var monthNote = sameMonth
            ? $"Покупка и возврат в одном месяце: расходы за {FormatMonth(result.RefundOccurredAtUtc)} меньше на эту сумму."
            : $"Уменьшит расходы за {FormatMonth(result.RefundOccurredAtUtc)}. Итоги за {FormatMonth(result.PurchaseOccurredAtUtc)} не меняются.";

        var lines = new List<string>
        {
            "↩️ Возврат оформлен",
            $"📂 Категория: {Escape(categoryName)}",
            $"💳 Счёт: {Escape(target.AccountName)}",
            $"💰 Сумма: {Escape(FormatAmount(result.CurrencyCode, result.Amount))}",
            $"📅 Дата возврата: {FormatDate(result.RefundOccurredAtUtc)}, покупка от {FormatDate(result.PurchaseOccurredAtUtc)}",
            Escape(monthNote)
        };

        if (result.RemainingAmount > 0m)
            lines.Add($"Ещё не возвращено: {Escape(FormatAmount(result.CurrencyCode, result.RemainingAmount))}");

        lines.Add("Ошиблись? Ответьте на это сообщение словом <code>отмена</code>.");

        return new TelegramResponse(string.Join("\n", lines), TelegramTextFormat.Html);
    }

    private async Task<TelegramResponse> CancelAsync(
        Guid userId,
        LinkedOperation target,
        string categoryName,
        CancellationToken ct)
    {
        await transactionsService.DeleteAsync(userId, target.Id, ct);

        var label = target.Type switch
        {
            TransactionType.Income => "Доход удалён",
            TransactionType.Refund => "Возврат удалён",
            _ => "Расход удалён"
        };

        var message =
            $"🗑 {label}: {categoryName} — {FormatAmount(target.CurrencyCode, target.Amount)} " +
            $"({target.AccountName}), {FormatDate(target.OccurredAt)}";

        return new TelegramResponse(Escape(message), TelegramTextFormat.Html);
    }

    private async Task<TelegramResponse> BuildChooseLineResponseAsync(
        Guid userId,
        ReplyAction action,
        IReadOnlyList<LinkedOperation> operations,
        CancellationToken ct)
    {
        var keyword = action == ReplyAction.Refund ? "возврат" : "отмена";
        var lines = new List<string>
        {
            $"В сообщении несколько операций. Укажите номер строки: <code>{keyword} #2</code>"
        };

        foreach (var operation in operations)
        {
            var categoryName = await LoadCategoryNameAsync(userId, operation.CategoryId, ct);
            lines.Add(Escape(
                $"[{operation.LineNumber}] {categoryName} — {FormatAmount(operation.CurrencyCode, operation.Amount)}"));
        }

        return new TelegramResponse(string.Join("\n", lines), TelegramTextFormat.Html);
    }

    private async Task<string> LoadCategoryNameAsync(Guid userId, Guid? categoryId, CancellationToken ct)
    {
        if (categoryId is null)
            return "Без категории";

        var name = await context.TransactionCategories
            .AsNoTracking()
            .Where(c => c.Id == categoryId && c.UserId == userId)
            .Select(c => c.Name)
            .FirstOrDefaultAsync(ct);

        return name ?? "Без категории";
    }

    private static bool TryParseReplyKeyword(string text, out ReplyAction action, out List<string> arguments)
    {
        action = default;
        arguments = [];

        var tokens = text.Split(' ', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries).ToList();
        if (tokens.Count == 0)
            return false;

        var keyword = tokens[0].Trim('.', '!', ',').ToLowerInvariant();
        if (RefundKeywords.Contains(keyword))
            action = ReplyAction.Refund;
        else if (CancelKeywords.Contains(keyword))
            action = ReplyAction.Cancel;
        else
            return false;

        arguments = tokens.Skip(1).ToList();
        return true;
    }

    /// <summary>
    /// Аргументы после ключевого слова: <c>#N</c> - строка многострочного сообщения;
    /// для возврата ещё сумма и дата после неё (<c>1500 05.12</c>) или только полная дата (<c>05.12.2026</c>).
    /// Короткая дата без суммы не принимается: <c>05.12</c> неотличима от суммы 5,12.
    /// </summary>
    private static bool TryParseReplyArguments(
        ReplyAction action,
        IReadOnlyList<string> arguments,
        DateTime nowUtc,
        out ReplyCommand command)
    {
        command = new ReplyCommand(action, null, null, null);

        int? lineNumber = null;
        var rest = new List<string>();
        foreach (var argument in arguments)
        {
            if (argument.StartsWith('#'))
            {
                if (lineNumber.HasValue ||
                    !int.TryParse(argument[1..], NumberStyles.None, CultureInfo.InvariantCulture, out var parsedLine) ||
                    parsedLine < 1)
                    return false;

                lineNumber = parsedLine;
                continue;
            }

            rest.Add(argument);
        }

        if (action == ReplyAction.Cancel)
        {
            command = command with { LineNumber = lineNumber };
            return rest.Count == 0;
        }

        decimal? amount = null;
        DateTime? occurredAt = null;

        switch (rest.Count)
        {
            case 0:
                break;
            case 1 when DateTime.TryParseExact(rest[0], FullDateFormats, CultureInfo.InvariantCulture,
                DateTimeStyles.None, out var fullDate):
                occurredAt = DateTime.SpecifyKind(fullDate, DateTimeKind.Utc);
                break;
            case 1:
                if (!TryParseAmount(rest[0], out var singleAmount) || singleAmount <= 0m)
                    return false;
                amount = singleAmount;
                break;
            case 2:
                if (!TryParseAmount(rest[0], out var pairAmount) || pairAmount <= 0m ||
                    !TryParseOccurredAt(rest[1], nowUtc, out var pairDate, out _))
                    return false;
                amount = pairAmount;
                occurredAt = pairDate;
                break;
            default:
                return false;
        }

        if (occurredAt > nowUtc.Date.AddDays(1))
            return false;

        command = new ReplyCommand(action, lineNumber, amount, occurredAt);
        return true;
    }

    private static string FormatMonth(DateTime date)
        => $"{MonthNames[date.Month - 1]} {date.Year.ToString(CultureInfo.InvariantCulture)}";
}
