import Link from 'next/link';

export default function PcListBackLink() {
  return (
    <Link href="/pcs" prefetch={false} className="ledger-action">
      全PC一覧へ戻る
    </Link>
  );
}