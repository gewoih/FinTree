namespace FinTree.Application.Transactions.Dto;

/// <param name="RemainingAmount">Сколько от покупки ещё не вернули после этого возврата.</param>
public sealed record RefundResult(
    Guid RefundId,
    Guid OriginalTransactionId,
    decimal Amount,
    string CurrencyCode,
    decimal RemainingAmount,
    DateTime PurchaseOccurredAtUtc,
    DateTime RefundOccurredAtUtc);
