'use client';

import { useEffect, useState, type FormEvent, type ChangeEvent } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import ECSLoadingState, { useECSLoadingState } from '@/components/ecs-loading-state';
import { LedgerFieldError, useLedgerFieldErrors } from '@/components/ledger-field-error';
import PcListBackLink from '@/components/pc-list-back-link';
import { ApiError, returnPC } from '@/services/pc-api';

interface ReturnFormData {
  returnReason: string;
  pcStatusAtReturn: string;
}

export default function ReturnPage() {
  const params = useParams<{ pcId: string | string[] }>();
  const rawPcId = params?.pcId;
  const pcId = Array.isArray(rawPcId) ? rawPcId[0] : rawPcId;
  const detailHref = pcId ? `/pcs/${encodeURIComponent(pcId)}` : '/pcs';

  const router = useRouter();
  const { data: session } = useSession();
  const ecsLoading = useECSLoadingState();
  const fields = useLedgerFieldErrors();
  const [formData, setFormData] = useState<ReturnFormData>({ returnReason: '', pcStatusAtReturn: '' });
  const [isLoading, setIsLoading] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!submitSuccess) return;
    const timer = setTimeout(() => router.push('/pcs'), 2000);
    return () => clearTimeout(timer);
  }, [submitSuccess, router]);

  const handleChange = (event: ChangeEvent<HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = event.target;
    setFormData((previous) => ({ ...previous, [name]: value }));
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (isLoading || submitSuccess) return;
    if (!pcId) {
      setErrorMessage('対象の管理番号が見つかりません。全PC一覧から対象のPCを確認してください。');
      return;
    }
    setIsLoading(true);
    setErrorMessage(null);

    try {
      await returnPC(pcId, { userId: session?.user?.id || '', ...formData }, {
        onRetryStateChange: ecsLoading.onRetryStateChange,
      });
      fields.resetErrors();
      setSubmitSuccess(true);
    } catch (error) {
      let text = 'PCを返却できませんでした。時間をおいて再度お試しください。';
      if (error instanceof ApiError) {
        if (error.status === 401 || error.status === 403) {
          text = '返却する権限がありません。ログイン状態と対象のPCを確認してください。';
        } else if (error.detail === 'start_timeout') {
          text = '返却処理が時間内に完了しませんでした。全PC一覧でPCの状態を確認してください。';
        }
      }
      setErrorMessage(text);
    } finally {
      ecsLoading.setIsLoading(false);
      setIsLoading(false);
    }
  };

  return (
    <main className="ledger-page ledger-narrow">
      <header className="ledger-header">
        <h1>PC返却</h1>
        <p className="ledger-description">対象の管理番号: <strong>{pcId}</strong></p>
        <div className="ledger-actions">
          <Link href={detailHref} prefetch={false} className="ledger-action">
            PC詳細に戻る
          </Link>
          <PcListBackLink />
        </div>
      </header>
      <section className="ledger-panel">
        <h2>返却情報</h2>
        <p className="ledger-description">返却理由と返却時の状態を入力してください。* は必須項目です。</p>
        {submitSuccess ? (
          <p role="status" className="ledger-notice ledger-success">
            返却処理が正常に完了しました。全PC一覧へ移動します。
          </p>
        ) : (
          <>
            {errorMessage && (
              <p role="alert" className="ledger-notice ledger-error">
                {errorMessage}
              </p>
            )}
            <ECSLoadingState variant="inline" isLoading={ecsLoading.isLoading} status={ecsLoading.status} remainingSeconds={ecsLoading.remainingSeconds} />
            <div role="status">{isLoading && !ecsLoading.isLoading && <p>PCの返却を処理しています。</p>}</div>
            <form onSubmit={handleSubmit}>
              <div className="ledger-field">
                <label htmlFor="returnReason">返却理由 *</label>
                <textarea {...fields.fieldProps('returnReason', '返却理由を入力してください。')} name="returnReason"
                  value={formData.returnReason} onChange={handleChange} required rows={4} />
                <LedgerFieldError id="returnReason" message={fields.errors.returnReason} />
              </div>
              <div className="ledger-field">
                <label htmlFor="pcStatusAtReturn">PCの状態（返却時） *</label>
                <select {...fields.fieldProps('pcStatusAtReturn', '返却時のPCの状態を選択してください。')} name="pcStatusAtReturn"
                  value={formData.pcStatusAtReturn} onChange={handleChange} required>
                  <option value="" disabled>状態を選択してください</option>
                  <option value="良好">良好 (目立った傷や故障なし)</option>
                  <option value="軽微な傷">軽微な傷 (外装に小さな傷など)</option>
                  <option value="動作不良">動作不良 (特定の機能に問題あり)</option>
                  <option value="その他">その他</option>
                </select>
                <LedgerFieldError id="pcStatusAtReturn" message={fields.errors.pcStatusAtReturn} />
              </div>
              <div className="ledger-actions">
                <button type="submit" className="ledger-action ledger-primary" disabled={isLoading}>
                  {isLoading ? '処理中...' : '返却を確定する'}
                </button>
                <Link href={detailHref} prefetch={false} className="ledger-action">
                  キャンセル
                </Link>
              </div>
            </form>
          </>
        )}
      </section>
    </main>
  );
}