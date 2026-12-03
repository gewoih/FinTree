import type { TransactionDto } from '@/types';

export interface TransactionFiltersValue {
  dateFrom?: string;
  dateTo?: string;
  categoryId?: string;
  uncategorized?: boolean;
  accountId?: string;
  search?: string;
  isMandatory?: boolean;
  page: number;
  pageSize: number;
}

export type TransactionModalMode =
  | { type: 'closed' }
  | { type: 'create' }
  | { type: 'edit-transaction'; transaction: TransactionDto };

export type TransactionDisplayRow = {
  id: string;
  occurredAt: string;
  accountName: string;
  amount: number;
  currencyCode: string;
  tone: 'Income' | 'Expense' | 'Refund';
  categoryName: string | null;
  categoryColor: string;
  categoryIcon: string | null;
  transaction: TransactionDto;
};

export const DEFAULT_TRANSACTION_FILTERS: TransactionFiltersValue = {
  page: 1,
  pageSize: 25,
};
