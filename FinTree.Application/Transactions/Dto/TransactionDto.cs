using FinTree.Domain.Transactions;

namespace FinTree.Application.Transactions.Dto;

public sealed record TransactionDto(
    Guid Id,
    Guid AccountId,
    decimal Amount,
    Guid? CategoryId,
    string? Description,
    DateTime OccuredAt,
    bool IsMandatory,
    TransactionType Type,
    bool IsTransfer,
    Guid? TransferId,
    decimal AmountInBaseCurrency,
    decimal OriginalAmount,
    string OriginalCurrencyCode,
    bool IsApproximateConversion,
    decimal ConversionRate,
    Guid? RefundOfTransactionId);
