'use client';

import { useCallback, useEffect, useState, type ReactNode } from 'react';
import ECSLoadingState, { useECSLoadingState } from '@/components/ecs-loading-state';
import { ApiError, getPCs } from '@/services/pc-api';
import type { PC } from '@/types/pc';

type PcListResult = { status: 'loading' } | { status: 'success'; pcs: PC[] } | { status: 'error'; message: string };

export function usePcList(filter?: 'Unused', enabled = true) {
  const [result, setResult] = useState<PcListResult>({ status: 'loading' });
  const { isLoading, status, remainingSeconds, setIsLoading, onRetryStateChange } = useECSLoadingState();

  const fetchPcs = useCallback(async () => {
    setResult({ status: 'loading' });
    try {
      const pcs = await getPCs(filter, { onRetryStateChange });
      if (!Array.isArray(pcs)) throw new Error('Invalid PC list');
      setResult({ status: 'success', pcs });
    } catch (error) {
      const label = filter ? '未使用PC一覧' : '全PC一覧';
      const retryHint = filter ? '時間をおいてページを再読み込みしてください。' : '時間をおいて再試行してください。';
      let message = `${label}を取得できませんでした。${retryHint}`;
      if (error instanceof ApiError) {
        if (error.status === 401 || error.status === 403) {
          message = 'アクセス権限がありません。ログイン状態を確認してください。';
        } else if (error.detail === 'start_timeout') {
          message = `${label}の取得が時間内に完了しませんでした。${retryHint}`;
        }
      }
      setResult({ status: 'error', message });
    } finally {
      setIsLoading(false);
    }
  }, [filter, onRetryStateChange, setIsLoading]);

  useEffect(() => {
    if (enabled) void fetchPcs();
  }, [enabled, fetchPcs]);

  return { result, fetchPcs, wait: { isLoading, status, remainingSeconds } };
}

export function PcListState({ list, label, emptyMessage, allowRetry = false, renderTable }: {
  list: ReturnType<typeof usePcList>;
  label: string;
  emptyMessage: string;
  allowRetry?: boolean;
  renderTable: (pcs: PC[]) => ReactNode;
}) {
  const { result, wait, fetchPcs } = list;
  return (
    <>
      <ECSLoadingState variant="inline" {...wait} />
      <div role="status">
        {result.status === 'loading' && !wait.isLoading && <p className="ledger-notice">{label}を読み込んでいます。</p>}
        {result.status === 'success' && result.pcs.length === 0 && <p className="ledger-notice">{emptyMessage}</p>}
      </div>
      {result.status === 'error' && (
        <div className="ledger-panel">
          <p role="alert" className="ledger-error">{result.message}</p>
          {allowRetry && <button type="button" className="ledger-action" onClick={fetchPcs}>再試行</button>}
        </div>
      )}
      {result.status === 'success' && result.pcs.length > 0 && renderTable(result.pcs)}
    </>
  );
}

export function PcListTable({ label, columns, wide = false, children }: {
  label: string;
  columns: string[];
  wide?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="ledger-scroll" role="region" aria-label={label} tabIndex={0}>
      <table className={wide ? 'ledger-wide-table' : undefined}>
        <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}