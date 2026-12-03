namespace FinTree.Domain.Transactions;

/// <summary>
/// Единственное место, где тип операции превращается в знак суммы.
/// Новый тип операции без ветки здесь падает, а не молча считается расходом.
/// </summary>
public static class TransactionTypeExtensions
{
    /// <summary>Типы, из которых складываются чистые расходы: расход и возврат.</summary>
    public static readonly IReadOnlyList<TransactionType> ExpenseSideTypes =
        [TransactionType.Expense, TransactionType.Refund];

    /// <summary>Изменение остатка счёта: доход и возврат пополняют, расход списывает.</summary>
    public static decimal ToBalanceDelta(this TransactionType type, decimal amount) => type switch
    {
        TransactionType.Income => amount,
        TransactionType.Refund => amount,
        TransactionType.Expense => -amount,
        _ => throw new ArgumentOutOfRangeException(nameof(type), type, "Неизвестный тип операции.")
    };

    /// <summary>Вклад в чистые расходы: расход увеличивает, возврат уменьшает, доход не влияет.</summary>
    public static decimal ToNetExpense(this TransactionType type, decimal amount) => type switch
    {
        TransactionType.Expense => amount,
        TransactionType.Refund => -amount,
        TransactionType.Income => 0m,
        _ => throw new ArgumentOutOfRangeException(nameof(type), type, "Неизвестный тип операции.")
    };

    public static bool IsExpenseSide(this TransactionType type)
        => type is TransactionType.Expense or TransactionType.Refund;
}
