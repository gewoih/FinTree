namespace FinTree.Domain.Transactions;

public enum TransactionType
{
    Income = 0,
    Expense = 1,

    /// <summary>
    /// Возврат денег за покупку: пополняет счёт и уменьшает расходы своей категории
    /// в месяце возврата. Доходом не считается. Всегда ссылается на исходный расход.
    /// </summary>
    Refund = 2
}
