'use client';

import { useState } from 'react';

type Field = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;

export function useLedgerFieldErrors() {
  const [errors, setErrors] = useState<Record<string, string>>({});

  function setError(id: string, message: string) {
    setErrors((previous) => ({ ...previous, [id]: message }));
  }

  function clearError(id: string) {
    setError(id, '');
  }

  function fieldProps(id: string, requiredMessage?: string) {
    return {
      id,
      'aria-invalid': errors[id] ? true as const : undefined,
      'aria-describedby': errors[id] ? `${id}-error` : undefined,
      onInvalid: requiredMessage ? (event: React.InvalidEvent<Field>) => {
        // 既定の制約検証は送信を止める。文言はブラウザーの言語に依存させない。
        event.preventDefault();
        const field = event.currentTarget;
        if (field.form?.querySelector(':invalid:not(fieldset)') === field) field.focus();
        setError(id, requiredMessage);
      } : undefined,
      onInput: () => {
        if (errors[id]) clearError(id);
      },
    };
  }

  return { errors, setError, clearError, resetErrors: () => setErrors({}), fieldProps };
}

export function LedgerFieldError({ id, message }: { id: string; message?: string }) {
  return <div role="alert">{message && <p id={`${id}-error`} className="ledger-error">{message}</p>}</div>;
}