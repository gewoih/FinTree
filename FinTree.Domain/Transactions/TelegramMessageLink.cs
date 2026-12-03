using FinTree.Domain.Base;

namespace FinTree.Domain.Transactions;

/// <summary>
/// Связь сообщения в Telegram с операцией, созданной из него. Хранится и для сообщения
/// пользователя, и для ответа бота: ответ "возврат" или "отмена" на любое из них
/// находит нужную операцию. Номер строки различает операции многострочного сообщения.
/// </summary>
public sealed class TelegramMessageLink : Entity
{
    public Guid UserId { get; private set; }
    public long ChatId { get; private set; }
    public int MessageId { get; private set; }
    public Guid TransactionId { get; private set; }
    public int LineNumber { get; private set; }

    private TelegramMessageLink()
    {
    }

    public TelegramMessageLink(Guid userId, long chatId, int messageId, Guid transactionId, int lineNumber)
    {
        ArgumentOutOfRangeException.ThrowIfEqual(userId, Guid.Empty, nameof(userId));
        ArgumentOutOfRangeException.ThrowIfEqual(transactionId, Guid.Empty, nameof(transactionId));
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(messageId, nameof(messageId));
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(lineNumber, nameof(lineNumber));

        UserId = userId;
        ChatId = chatId;
        MessageId = messageId;
        TransactionId = transactionId;
        LineNumber = lineNumber;
    }
}
