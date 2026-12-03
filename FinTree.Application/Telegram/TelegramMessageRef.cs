namespace FinTree.Application.Telegram;

/// <summary>Адрес сообщения в Telegram: чат и номер сообщения в нём.</summary>
public readonly record struct TelegramMessageRef(long ChatId, int MessageId);
