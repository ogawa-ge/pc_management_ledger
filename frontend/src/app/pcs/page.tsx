'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { signOut, useSession } from 'next-auth/react';
import { PcListState, PcListTable, usePcList } from '@/components/pc-list-state';
import { formatSpecValue, getStatusDisplay } from '@/lib/utils';
import { matchesSerialNumber, toSerialNumberMatchKey } from '@/lib/bios-serial-number';
import type { PC } from '@/types/pc';

const columns = ['管理番号', 'ユーザー', 'モデル名', 'シリアル番号', 'ステータス', '操作'];

export default function PcsPage() {
  const { data: session, status } = useSession();
  const router = useRouter();
  const list = usePcList(undefined, status === 'authenticated');
  const isAdmin = session?.user?.role === 'Admin';
  const [serialNumberQuery, setSerialNumberQuery] = useState('');

  useEffect(() => {
    if (status === 'unauthenticated') router.push('/login');
  }, [status, router]);

  if (status === 'unauthenticated') return null;

  const renderSearchableTable = (pcs: PC[]) => {
    const isFiltering = Boolean(toSerialNumberMatchKey(serialNumberQuery));
    const matchedPcs = pcs.filter((pc) => matchesSerialNumber(pc.serialNumber, serialNumberQuery));
    return (
      <>
        <div className="ledger-panel">
          <div className="ledger-field">
            <label htmlFor="serialNumberQuery">シリアル番号で検索</label>
            <input id="serialNumberQuery" type="search" value={serialNumberQuery}
              onChange={(event) => setSerialNumberQuery(event.target.value)} />
            <div role="status">
              {isFiltering && (matchedPcs.length > 0
                ? <p className="ledger-notice">{matchedPcs.length}件が一致しました。</p>
                : <p className="ledger-notice">該当するPCがありません。</p>)}
            </div>
          </div>
        </div>
        {matchedPcs.length > 0 && (
          <PcListTable label="全PC一覧の表" columns={columns}>
            {matchedPcs.map((pc) => (
              <tr key={pc.pcId}>
                <th scope="row">{pc.pcId}</th>
                <td>{pc.ownerName || '未割り当て'}</td>
                <td>{formatSpecValue(pc.model)}</td>
                <td>{formatSpecValue(pc.serialNumber)}</td>
                <td><span className="ledger-badge">{getStatusDisplay(pc.status)}</span></td>
                <td><Link href={`/pcs/${pc.pcId}`} prefetch={false}>詳細</Link></td>
              </tr>
            ))}
          </PcListTable>
        )}
      </>
    );
  };

  return (
    <main className="ledger-page">
      <header className="ledger-header">
        <p className="ledger-description">PC管理台帳</p>
        <h1>全PC一覧</h1>
        <p className="ledger-description">管理番号や利用状況を確認できます。</p>
        {status === 'authenticated' && (
          <>
            <div className="ledger-actions">
              {session?.user && <span className="ledger-badge">{isAdmin ? '管理者 (Admin)' : '一般ユーザー (User)'}</span>}
              <span>{session?.user?.name || session?.user?.email}</span>
              <button type="button" className="ledger-action" onClick={() => signOut({ callbackUrl: '/login' })}>ログアウト</button>
            </div>
            <div className="ledger-actions">
              <Link href="/pcs/register" prefetch={false} className="ledger-action ledger-primary">PC新規登録</Link>
              <Link href="/pcs/unused" prefetch={false} className="ledger-action">未使用PC一覧</Link>
              {isAdmin && (
                <button type="button" className="ledger-action" onClick={() => alert('CSVダウンロード機能が実装されます (T031)')}>
                  CSVダウンロード
                </button>
              )}
            </div>
          </>
        )}
      </header>
      {status === 'loading' ? <p role="status" className="ledger-notice">ログイン状態を確認しています。</p> : (
        <PcListState list={list} label="全PC一覧" emptyMessage="登録されているPCはありません。" allowRetry
          renderTable={renderSearchableTable}
        />
      )}
    </main>
  );
}
