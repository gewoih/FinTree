using FinTree.Domain.Transactions;

namespace FinTree.Application.Analytics.Shared;

/// <summary>
/// Снэпшот транзакции с суммой, уже переведённой в базовую валюту пользователя.
/// Конвертация выполняется один раз в <see cref="Services.DashboardService"/> —
/// под-сервисы работают только с готовыми суммами и не обращаются к курсам валют.
/// Возврат сюда приходит как расход с отрицательной суммой (см. <see cref="Create"/>),
/// поэтому <see cref="Type"/> здесь только Income или Expense, а суммы расходов — чистые.
/// </summary>
public sealed record ConvertedTransactionSnapshot(
    DateTime OccurredAtUtc,
    TransactionType Type,
    decimal AmountInBaseCurrency,
    Guid? CategoryId,
    bool IsMandatory)
{
    /// <summary>
    /// Возврат уменьшает расходы своей категории в дне и месяце, когда пришли деньги:
    /// превращаем его в расход со знаком минус, и все агрегаты расходов считают чистую сумму.
    /// </summary>
    public static ConvertedTransactionSnapshot Create(
        DateTime occurredAtUtc,
        TransactionType type,
        decimal amountInBaseCurrency,
        Guid? categoryId,
        bool isMandatory)
        => type.IsExpenseSide()
            ? new ConvertedTransactionSnapshot(occurredAtUtc, TransactionType.Expense,
                type.ToNetExpense(amountInBaseCurrency), categoryId, isMandatory)
            : new ConvertedTransactionSnapshot(occurredAtUtc, type, amountInBaseCurrency, categoryId, isMandatory);
}
