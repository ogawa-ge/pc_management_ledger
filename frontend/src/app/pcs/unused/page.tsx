'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import PcListBackLink from '@/components/pc-list-back-link';
import { PcListState, PcListTable, usePcList } from '@/components/pc-list-state';
import { formatSpecValue, getPcTypeDisplay } from '@/lib/utils';

const columns = ['管理番号', 'タイプ', 'メーカー', 'モデル', 'CPU', 'メモリ', 'ストレージ', 'OS', '登録日', '操作'];

const formatDate = (value?: string | null): string => {
  if (!value) return '-';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return '-';
  return parsed.toLocaleDateString('ja-JP');
};

export default function UnusedPcsPage() {
  const { status } = useSession();
  const router = useRouter();
  const list = usePcList('Unused', status === 'authenticated');

  useEffect(() => {
    if (status === 'unauthenticated') router.push('/login');
  }, [status, router]);

  if (status === 'unauthenticated') return null;

  return (
    <main className="ledger-page">
      <header className="ledger-header">
        <h1>未使用PC一覧</h1>
        <p className="ledger-description">現在使われていないPCのスペックを確認できます。</p>
        <PcListBackLink />
      </header>
      {status === 'loading' ? <p role="status" className="ledger-notice">ログイン状態を確認しています。</p> : (
        <PcListState list={list} label="未使用PC一覧" emptyMessage="未使用のPCはありません。" allowRetry
          renderTable={(pcs) => (
            <PcListTable label="未使用PC一覧の表" columns={columns} wide>
              {pcs.map((pc) => (
                <tr key={pc.pcId}>
                  <th scope="row">{pc.pcId}</th>
                  <td>{getPcTypeDisplay(pc.type)}</td>
                  <td>{formatSpecValue(pc.manufacturer)}</td>
                  <td>{formatSpecValue(pc.model)}</td>
                  <td>{formatSpecValue(pc.cpu)}</td>
                  <td>{formatSpecValue(pc.memory)}</td>
                  <td>{formatSpecValue(pc.storage)}</td>
                  <td>{formatSpecValue(pc.os)}</td>
                  <td>{formatDate(pc.createdAt)}</td>
                  <td><Link href={`/pcs/${pc.pcId}`} prefetch={false}>詳細</Link></td>
                </tr>
              ))}
            </PcListTable>
          )}
        />
      )}
    </main>
  );
}