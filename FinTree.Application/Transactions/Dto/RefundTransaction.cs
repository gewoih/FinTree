namespace FinTree.Application.Transactions.Dto;

/// <param name="Amount">Сумма возврата; пусто - весь невозвращённый остаток покупки.</param>
/// <param name="OccurredAt">Когда пришли деньги; пусто - сегодня.</param>
public sealed record RefundTransaction(decimal? Amount, DateTime? OccurredAt);
