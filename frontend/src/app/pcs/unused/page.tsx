'use client';

import Link from 'next/link';
import PcListBackLink from '@/components/pc-list-back-link';
import { PcListState, PcListTable, usePcList } from '@/components/pc-list-state';

const columns = ['管理番号', 'タイプ', 'メーカー', 'モデル', 'CPU', 'メモリ', 'ストレージ', 'OS', '登録日', '操作'];

export default function UnusedPcsPage() {
  const list = usePcList('Unused');

  return (
    <main className="ledger-page">
      <header className="ledger-header">
        <h1>未使用PC一覧</h1>
        <p className="ledger-description">現在使われていないPCのスペックを確認できます。</p>
        <PcListBackLink />
      </header>
      <PcListState list={list} label="未使用PC一覧" emptyMessage="未使用のPCはありません。"
        renderTable={(pcs) => (
          <PcListTable label="未使用PC一覧の表" columns={columns} wide>
            {pcs.map((pc) => (
              <tr key={pc.pcId}>
                <th scope="row">{pc.pcId}</th>
                <td>{pc.type}</td>
                <td>{pc.manufacturer}</td>
                <td>{pc.model}</td>
                <td>{pc.cpu}</td>
                <td>{pc.memory}</td>
                <td>{pc.storage}</td>
                <td>{pc.os}</td>
                <td>{new Date(pc.createdAt).toLocaleDateString('ja-JP')}</td>
                <td><Link href={`/pcs/${pc.pcId}`} prefetch={false}>詳細</Link></td>
              </tr>
            ))}
          </PcListTable>
        )}
      />
    </main>
  );
}