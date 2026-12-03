import { useState } from 'react';
import { Loader2, RotateCcw, Trash2 } from 'lucide-react';
import { Controller } from 'react-hook-form';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { FormField } from '@/components/common/FormField';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Input } from '@/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import type { AccountDto, TransactionCategoryDto, TransactionDto } from '@/types';
import { DatePopoverField } from './DatePopoverField';
import { RefundDialog } from './RefundDialog';
import type { TransactionModalMode } from './transactionModels';
import { getTodayDateValue } from './transactionUtils';
import { useTransactionForm } from './useTransactionForm';
import { UNCATEGORIZED_SELECT_VALUE } from '@/constants/uncategorized';

interface TransactionFormModalProps {
  open: boolean;
  mode: Exclude<TransactionModalMode, { type: 'closed' }>;
  accounts: AccountDto[];
  categories: TransactionCategoryDto[];
  readonly?: boolean;
  onDeleteTransaction?: (transaction: TransactionDto) => Promise<void>;
  isDeletePending?: boolean;
  onClose: () => void;
}

export function TransactionFormModal({
  open,
  mode,
  accounts,
  categories,
  readonly = false,
  onDeleteTransaction,
  isDeletePending = false,
  onClose,
}: TransactionFormModalProps) {
  const {
    form,
    transactionType,
    transactionAccount,
    filteredCategories,
    isEditMode,
    isDeleteDialogOpen,
    setIsDeleteDialogOpen,
    submitTransaction,
    handleDelete,
    amount,
  } = useTransactionForm({
    open,
    mode,
    accounts,
    categories,
    readonly,
    onDeleteTransaction,
    onClose,
  });

  // Возврат оформляется ответом в Telegram и не редактируется: форма расхода превратила бы его в покупку.
  const isRefund = mode.type === 'edit-transaction' && mode.transaction.type === 'Refund';
  const refundableExpense =
    !readonly && mode.type === 'edit-transaction' && mode.transaction.type === 'Expense'
      ? mode.transaction
      : null;
  const [isRefundDialogOpen, setIsRefundDialogOpen] = useState(false);

  return (
    <>
      <Dialog open={open} onOpenChange={(nextOpen) => !nextOpen && onClose()}>
        <DialogContent className="max-w-[calc(100vw-1rem)] sm:max-w-[520px]">
          <DialogHeader>
            <DialogTitle>
              {isRefund
                ? 'Возврат'
                : isEditMode
                  ? 'Редактирование транзакции'
                  : 'Добавить операцию'}
            </DialogTitle>
            <DialogDescription>
              {isRefund
                ? 'Деньги за покупку вернулись. Возврат уменьшает расходы категории в месяце возврата. Изменить его нельзя — только удалить.'
                : 'Сохранение обновит историю операций.'}
            </DialogDescription>
          </DialogHeader>

          <form className="flex min-h-0 flex-1 flex-col" onSubmit={submitTransaction} noValidate>
            <DialogBody className="space-y-4 pb-1">
              <fieldset disabled={isRefund} className="contents">
              {isRefund ? null : (
              <div className="grid grid-cols-2 gap-2">
              {(['Income', 'Expense'] as const).map((value) => (
                <Button
                  key={value}
                  type="button"
                  variant={transactionType === value ? 'default' : 'outline'}
                  className="min-h-[44px] rounded-xl"
                  disabled={isEditMode}
                  onClick={() => {
                    form.setValue('transactionType', value);
                    form.setValue('categoryId', '');
                  }}
                >
                  {value === 'Income' ? 'Доход' : 'Расход'}
                </Button>
              ))}
            </div>
              )}

            <div className="grid gap-4 sm:grid-cols-2">
              <FormField
                label="Сумма"
                required
                error={form.formState.errors.amount?.message}
              >
                <Input
                  type="number"
                  step="0.01"
                  inputMode="decimal"
                  placeholder="0"
                  {...form.register('amount')}
                />
              </FormField>

              <div className="space-y-1.5">
                <div className="text-sm font-semibold text-muted-foreground">
                  Дата
                </div>
                <Controller
                  control={form.control}
                  name="occurredAt"
                  render={({ field }) => (
                    <DatePopoverField
                      label="Дата"
                      value={field.value}
                      max={getTodayDateValue()}
                      placeholder="Выберите дату"
                      onChange={(nextValue) => field.onChange(nextValue ?? '')}
                    />
                  )}
                />
                {form.formState.errors.occurredAt?.message ? (
                  <p className="text-sm text-destructive">
                    {form.formState.errors.occurredAt.message}
                  </p>
                ) : null}
              </div>
            </div>

            <FormField
              label="Категория"
              error={form.formState.errors.categoryId?.message}
            >
              <Controller
                control={form.control}
                name="categoryId"
                render={({ field }) => (
                  <Select
                    value={field.value ?? UNCATEGORIZED_SELECT_VALUE}
                    onValueChange={(v) =>
                      field.onChange(v === UNCATEGORIZED_SELECT_VALUE ? undefined : v)
                    }
                  >
                    <SelectTrigger className="h-11 w-full rounded-xl">
                      <SelectValue placeholder="Без категории" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value={UNCATEGORIZED_SELECT_VALUE}>Без категории</SelectItem>
                      {filteredCategories.map((category) => (
                        <SelectItem key={category.id} value={category.id}>
                          {category.name}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </FormField>

            <FormField
              label={`Счёт${transactionAccount ? ` · ${transactionAccount.currencyCode}` : ''}`}
              required
              error={form.formState.errors.accountId?.message}
            >
              <Controller
                control={form.control}
                name="accountId"
                render={({ field }) => (
                  <Select value={field.value} onValueChange={field.onChange}>
                    <SelectTrigger className="h-11 w-full rounded-xl">
                      <SelectValue placeholder="Выберите счёт" />
                    </SelectTrigger>
                    <SelectContent>
                      {accounts.map((account) => (
                        <SelectItem key={account.id} value={account.id}>
                          {account.name} · {account.currencyCode}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}
              />
            </FormField>

            <FormField
              label="Описание"
              error={form.formState.errors.description?.message}
            >
              <Textarea
                placeholder="Комментарий (необязательно)"
                {...form.register('description')}
              />
            </FormField>

            <label className="flex min-h-[44px] items-start gap-3 rounded-2xl border border-border bg-muted/25 px-3 py-3">
              <Controller
                control={form.control}
                name="isMandatory"
                render={({ field }) => (
                  <Checkbox checked={field.value} onCheckedChange={field.onChange} />
                )}
              />
              <span className="text-sm text-muted-foreground">
                Обязательный платёж. Такие расходы отдельно учитываются в аналитике.
              </span>
            </label>
              </fieldset>
            </DialogBody>

            <DialogFooter>
              {isEditMode ? (
                <Button
                  type="button"
                  variant="destructive"
                  className="sm:mr-auto"
                  disabled={isDeletePending}
                  onClick={() => setIsDeleteDialogOpen(true)}
                >
                  <Trash2 className="size-4" />
                  Удалить
                </Button>
              ) : null}
              {refundableExpense ? (
                <Button
                  type="button"
                  variant="outline"
                  disabled={form.formState.isSubmitting || isDeletePending}
                  onClick={() => setIsRefundDialogOpen(true)}
                >
                  <RotateCcw className="size-4" />
                  Оформить возврат
                </Button>
              ) : null}
              <Button
                type="button"
                variant="outline"
                disabled={form.formState.isSubmitting || isDeletePending}
                onClick={onClose}
              >
                Отмена
              </Button>
              {isRefund ? null : (
                <Button
                  type="submit"
                  disabled={!amount || form.formState.isSubmitting || isDeletePending}
                >
                  {form.formState.isSubmitting && (
                    <Loader2 className="size-4 animate-spin" />
                  )}
                  Сохранить
                </Button>
              )}
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {refundableExpense ? (
        <RefundDialog
          open={isRefundDialogOpen}
          transaction={refundableExpense}
          currencyCode={
            accounts.find((account) => account.id === refundableExpense.accountId)?.currencyCode ?? 'RUB'
          }
          onClose={() => setIsRefundDialogOpen(false)}
          onRefunded={() => {
            setIsRefundDialogOpen(false);
            onClose();
          }}
        />
      ) : null}

      <ConfirmDialog
        open={isDeleteDialogOpen}
        onOpenChange={setIsDeleteDialogOpen}
        title="Удалить транзакцию?"
        description="Это действие нельзя отменить."
        confirmLabel="Удалить"
        variant="destructive"
        isLoading={isDeletePending}
        onConfirm={() => {
          void handleDelete();
        }}
      />
    </>
  );
}
