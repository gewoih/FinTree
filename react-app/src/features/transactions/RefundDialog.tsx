import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import * as transactionsApi from '@/api/transactions';
import { queryKeys } from '@/api/queryKeys';
import { FormField } from '@/components/common/FormField';
import { Button } from '@/components/ui/button';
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
import type { TransactionDto } from '@/types';
import { formatCurrency } from '@/utils/format';
import { resolveApiErrorMessage } from '@/utils/errors';
import { DatePopoverField } from './DatePopoverField';
import { getTodayDateValue, toDateInputValue, toIsoDateAtNoon } from './transactionUtils';

interface RefundDialogProps {
  open: boolean;
  transaction: TransactionDto;
  currencyCode: string;
  onClose: () => void;
  /** Возврат оформлен: закрыть и форму расхода. */
  onRefunded: () => void;
}

/**
 * Возврат денег за покупку. Сумма пустая — вернуть весь невозвращённый остаток;
 * сколько уже вернули, знает бэкенд и сообщит, если сумма больше остатка.
 */
export function RefundDialog({ open, transaction, currencyCode, onClose, onRefunded }: RefundDialogProps) {
  const queryClient = useQueryClient();
  const [amount, setAmount] = useState('');
  const [occurredAt, setOccurredAt] = useState(getTodayDateValue());
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (open) {
      setAmount('');
      setOccurredAt(getTodayDateValue());
    }
  }, [open]);

  const parsedAmount = amount.trim() === '' ? null : Number(amount.replace(',', '.'));
  const isAmountInvalid = parsedAmount !== null && (!Number.isFinite(parsedAmount) || parsedAmount <= 0);

  const submit = async () => {
    if (isAmountInvalid || !occurredAt) {
      return;
    }

    setIsSubmitting(true);
    try {
      const result = await transactionsApi.refundTransaction(transaction.id, {
        amount: parsedAmount,
        occurredAt: toIsoDateAtNoon(occurredAt),
      });

      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.transactions.all() }),
        queryClient.invalidateQueries({ queryKey: queryKeys.accounts.all() }),
        queryClient.invalidateQueries({ queryKey: queryKeys.analytics.all() }),
      ]);

      const remaining = result.remainingAmount > 0
        ? ` Ещё не возвращено: ${formatCurrency(result.remainingAmount, result.currencyCode)}.`
        : '';
      toast.success(`Возврат ${formatCurrency(result.amount, result.currencyCode)} оформлен.${remaining}`);
      onRefunded();
    } catch (error) {
      toast.error(resolveApiErrorMessage(error, 'Не удалось оформить возврат.'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={(nextOpen) => !nextOpen && onClose()}>
      <DialogContent className="max-w-[calc(100vw-1rem)] sm:max-w-[440px]">
        <DialogHeader>
          <DialogTitle>Оформить возврат</DialogTitle>
          <DialogDescription>
            Покупка на {formatCurrency(transaction.amount, currencyCode)}. Возврат уменьшит расходы
            этой категории в месяце, когда пришли деньги; прошлые месяцы не изменятся.
          </DialogDescription>
        </DialogHeader>

        <DialogBody className="space-y-4 pb-1">
          <FormField
            label="Сумма возврата"
            error={isAmountInvalid ? 'Введите сумму больше нуля' : undefined}
          >
            <Input
              type="number"
              step="0.01"
              inputMode="decimal"
              placeholder="Вся сумма"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
            />
          </FormField>
          <p className="-mt-2 text-sm text-muted-foreground">
            Оставьте пустым, чтобы вернуть всю ещё не возвращённую сумму.
          </p>

          <div className="space-y-1.5">
            <div className="text-sm font-semibold text-muted-foreground">Когда пришли деньги</div>
            <DatePopoverField
              label="Дата возврата"
              value={occurredAt}
              min={toDateInputValue(transaction.occurredAt)}
              max={getTodayDateValue()}
              placeholder="Выберите дату"
              onChange={(nextValue) => setOccurredAt(nextValue ?? '')}
            />
          </div>
        </DialogBody>

        <DialogFooter>
          <Button type="button" variant="outline" disabled={isSubmitting} onClick={onClose}>
            Отмена
          </Button>
          <Button
            type="button"
            disabled={isSubmitting || isAmountInvalid || !occurredAt}
            onClick={() => void submit()}
          >
            {isSubmitting && <Loader2 className="size-4 animate-spin" />}
            Оформить возврат
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
