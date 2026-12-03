'use client';

import { useState, useEffect, useCallback, useRef, type FormEvent } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import type { PC } from '@/types/pc';
import TerminalCommand from '@/components/terminal-command';
import PcListBackLink from '@/components/pc-list-back-link';
import ECSLoadingState, { useECSLoadingState } from '@/components/ecs-loading-state';
import { LedgerFieldError, useLedgerFieldErrors } from '@/components/ledger-field-error';
import { ApiError, type PcSpecsError, getPCById, parseSpecs, updatePC } from '@/services/pc-api';
import { SPEC_TERMINAL_COMMAND } from '@/lib/spec-terminal-command';
import { formatSpecValue, getPcTypeDisplay, getStatusDisplay } from '@/lib/utils';

type EditableSpecKey =
  | 'pcName'
  | 'os'
  | 'cpu'
  | 'memory'
  | 'storage'
  | 'model'
  | 'serialNumber'
  | 'manufacturer'
  | 'gpu';

type EditableSpecs = Record<EditableSpecKey, string>;

const initialSpecs: EditableSpecs = {
  pcName: '',
  os: '',
  cpu: '',
  memory: '',
  storage: '',
  model: '',
  serialNumber: '',
  manufacturer: '',
  gpu: '',
};

const specFields: ReadonlyArray<{
  id: EditableSpecKey;
  label: string;
  requiredMessage?: string;
}> = [
  { id: 'pcName', label: 'PC名', requiredMessage: 'PC名を入力してください。' },
  { id: 'os', label: 'OS', requiredMessage: 'OSを入力してください。' },
  { id: 'cpu', label: 'CPU', requiredMessage: 'CPUを入力してください。' },
  { id: 'memory', label: 'メモリ (GB)', requiredMessage: 'メモリを入力してください。' },
  { id: 'storage', label: 'ストレージ (GB)', requiredMessage: 'ストレージを入力してください。' },
  {
    id: 'model',
    label: 'モデル',
    requiredMessage: 'モデル名を入力してください。自動抽出で取得できなかった場合は手動で入力してください。',
  },
  { id: 'serialNumber', label: 'シリアル番号', requiredMessage: 'シリアル番号を入力してください。' },
  { id: 'manufacturer', label: 'メーカー' },
  { id: 'gpu', label: 'GPU' },
];

const formatDateTime = (value?: string | null): string => {
  if (!value) return '-';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString('ja-JP');
};

const normalizeDecimalSpec = (value: string | number | null | undefined): string | null => {
  if (value == null) return null;
  const trimmed = String(value).trim();
  if (!trimmed) return null;
  const numeric = Number(trimmed);
  return Number.isFinite(numeric) ? numeric.toFixed(1) : trimmed;
};

const normalizeTextSpec = (value: string | null | undefined): string | null => {
  if (value == null) return null;
  const trimmed = String(value).trim();
  return trimmed || null;
};

function OperationWait({
  wait,
  pending,
  message,
}: {
  wait: ReturnType<typeof useECSLoadingState>;
  pending: boolean;
  message: string;
}) {
  return (
    <>
      <ECSLoadingState
        variant="inline"
        isLoading={wait.isLoading}
        status={wait.status}
        remainingSeconds={wait.remainingSeconds}
      />
      <div role="status">
        {pending && !wait.isLoading && <p className="ledger-notice">{message}</p>}
      </div>
    </>
  );
}

export default function PcEditPage() {
  const params = useParams<{ pcId: string | string[] }>();
  const rawPcId = params?.pcId;
  const pcId = Array.isArray(rawPcId) ? rawPcId[0] : rawPcId;

  const { data: session, status: sessionStatus } = useSession();
  const router = useRouter();
  const fields = useLedgerFieldErrors();
  const redirectTimerRef = useRef<number | null>(null);

  const loadWait = useECSLoadingState();
  const extractionWait = useECSLoadingState();
  const saveWait = useECSLoadingState();
  const { onRetryStateChange: onLoadRetry, setIsLoading: setLoadWaiting } = loadWait;

  const [pc, setPc] = useState<PC | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [specs, setSpecs] = useState<EditableSpecs>(initialSpecs);
  const [terminalOutput, setTerminalOutput] = useState('');
  const [isExtracting, setIsExtracting] = useState(false);
  const [extractionMessage, setExtractionMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  useEffect(() => {
    return () => {
      if (redirectTimerRef.current !== null) {
        window.clearTimeout(redirectTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (sessionStatus === 'unauthenticated') {
      router.push('/login');
    }
  }, [sessionStatus, router]);

  const fetchPc = useCallback(async () => {
    if (!pcId) {
      setNotFound(true);
      setLoading(false);
      return;
    }

    setLoading(true);
    setLoadError(null);
    setNotFound(false);

    try {
      const data = await getPCById(pcId, { onRetryStateChange: onLoadRetry });
      setPc(data);
      setSpecs({
        pcName: data.pcName ?? '',
        os: data.os ?? '',
        cpu: data.cpu ?? '',
        memory: data.memory ?? '',
        storage: data.storage ?? '',
        model: data.model ?? '',
        serialNumber: data.serialNumber ?? '',
        manufacturer: data.manufacturer ?? '',
        gpu: data.gpu ?? '',
      });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 404) {
          setNotFound(true);
        } else if (err.status === 401 || err.status === 403) {
          setLoadError('アクセス権限がありません。ログイン状態を確認してください。');
        } else if (err.detail === 'start_timeout') {
          setLoadError(err.message);
        } else if (err.status >= 500) {
          setLoadError('サーバーでエラーが発生しました。しばらく経ってから再試行してください。');
        } else {
          setLoadError('PC詳細情報の取得に失敗しました。時間をおいて再試行してください。');
        }
      } else {
        setLoadError('PC詳細情報の取得に失敗しました。時間をおいて再試行してください。');
      }
    } finally {
      setLoadWaiting(false);
      setLoading(false);
    }
  }, [pcId, onLoadRetry, setLoadWaiting]);

  useEffect(() => {
    if (sessionStatus === 'authenticated') {
      void fetchPc();
    }
  }, [sessionStatus, fetchPc]);

  const handleExtract = async () => {
    setExtractionMessage(null);
    fields.clearError('terminalOutput');

    if (!terminalOutput.trim()) {
      fields.setError('terminalOutput', 'ターミナルの実行結果を貼り付けてください。');
      return;
    }

    let parsedJson: unknown;
    try {
      parsedJson = JSON.parse(terminalOutput);
    } catch {
      fields.setError('terminalOutput', 'JSON形式で貼り付けてください。');
      return;
    }

    // シリアル番号は外部AI（Gemini API）へ送信せず画面側で直接読み取る（Issue #36 セキュリティ要件）
    let extractedSerial: string | null = null;
    if (typeof parsedJson === 'object' && parsedJson !== null && 'BiosSerialNumber' in parsedJson) {
      const rawSerial = (parsedJson as { BiosSerialNumber?: unknown }).BiosSerialNumber;
      if (typeof rawSerial === 'string' && rawSerial.trim()) {
        extractedSerial = rawSerial.trim();
      }
    }

    setIsExtracting(true);
    try {
      const result = await parseSpecs(terminalOutput, {
        onRetryStateChange: extractionWait.onRetryStateChange,
      });

      if ('error' in result) {
        const errorResult = result as PcSpecsError;
        setExtractionMessage({
          type: 'error',
          text: errorResult.retriesExhausted
            ? '自動抽出に3回失敗しました。下のフォームに手動で入力してください。'
            : '自動抽出に失敗しました。貼り付け内容を確認するか、下のフォームに手動で入力してください。',
        });
        return;
      }

      // 抽出できた非空項目のみ上書きし、取得できなかった項目の既存入力値は保持する
      setSpecs((prev) => ({
        pcName: normalizeTextSpec(result.pcName) ?? prev.pcName,
        os: normalizeTextSpec(result.os) ?? prev.os,
        cpu: normalizeTextSpec(result.cpu) ?? prev.cpu,
        memory: normalizeDecimalSpec(result.memory) ?? prev.memory,
        storage: normalizeDecimalSpec(result.storage) ?? prev.storage,
        manufacturer: normalizeTextSpec(result.manufacturer) ?? prev.manufacturer,
        model: normalizeTextSpec(result.model) ?? prev.model,
        gpu: normalizeTextSpec(result.gpu) ?? prev.gpu,
        serialNumber: extractedSerial ?? prev.serialNumber,
      }));

      setExtractionMessage({
        type: 'success',
        text: 'スペック情報をフォームに反映しました。内容を確認・調整のうえ保存してください。',
      });
    } catch (err) {
      console.error('スペック抽出エラー:', err);
      setExtractionMessage({
        type: 'error',
        text:
          err instanceof ApiError && err.detail === 'start_timeout'
            ? err.message
            : '自動抽出に失敗しました。通信状況を確認するか、下のフォームに手動で入力してください。',
      });
    } finally {
      extractionWait.setIsLoading(false);
      setIsExtracting(false);
    }
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!pc || !session?.user?.id || isSubmitting) return;

    fields.resetErrors();
    setSaveError(null);

    const missingFields = specFields.filter(
      (field) => field.requiredMessage && !specs[field.id].trim(),
    );
    if (missingFields.length > 0) {
      missingFields.forEach((field) => {
        if (field.requiredMessage) {
          fields.setError(field.id, field.requiredMessage);
        }
      });
      setSaveError(
        `必須項目が入力されていません: ${missingFields.map((field) => field.label).join(', ')}`,
      );
      const firstInput = document.getElementById(missingFields[0].id);
      if (firstInput instanceof HTMLElement) {
        firstInput.focus();
      }
      return;
    }

    setIsSubmitting(true);
    setSaveSuccess(false);

    try {
      const updated = await updatePC(
        pc.pcId,
        {
          pcName: specs.pcName.trim(),
          os: specs.os.trim(),
          cpu: specs.cpu.trim(),
          memory: specs.memory.trim(),
          storage: specs.storage.trim(),
          model: specs.model.trim(),
          serialNumber: specs.serialNumber.trim(),
          manufacturer: specs.manufacturer.trim() || null,
          gpu: specs.gpu.trim() || null,
        },
        session.user.id,
        { onRetryStateChange: saveWait.onRetryStateChange },
      );

      setPc(updated);
      setSaveSuccess(true);
      redirectTimerRef.current = window.setTimeout(() => {
        router.push(`/pcs/${encodeURIComponent(pc.pcId)}`);
      }, 1500);
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 400) {
          setSaveError(err.detail || '入力内容を確認してください。');
        } else if (err.status === 401) {
          setSaveError('アクセス権限がありません。ログイン状態を確認してください。');
        } else if (err.status === 403) {
          setSaveError('このPCを編集する権限がありません。');
        } else if (err.status === 404) {
          setSaveError('対象のPCが見つかりませんでした。');
        } else if (err.detail === 'start_timeout') {
          setSaveError(err.message);
        } else if (err.status >= 500) {
          setSaveError('サーバーでエラーが発生しました。しばらく経ってから再試行してください。');
        } else {
          setSaveError('PC情報の更新に失敗しました。時間をおいて再試行してください。');
        }
      } else {
        setSaveError('PC情報の更新に失敗しました。時間をおいて再試行してください。');
      }
    } finally {
      saveWait.setIsLoading(false);
      setIsSubmitting(false);
    }
  };

  if (sessionStatus === 'unauthenticated') {
    return null;
  }

  const detailHref = pcId ? `/pcs/${encodeURIComponent(pcId)}` : '/pcs';

  if (sessionStatus === 'loading' || loading) {
    return (
      <main className="ledger-page ledger-narrow">
        <header className="ledger-header">
          <h1>PC情報編集</h1>
          <p className="ledger-description">PCの基本情報・スペック情報を読み込んでいます。</p>
          <div className="ledger-actions">
            <PcListBackLink />
          </div>
        </header>
        <section className="ledger-panel">
          <OperationWait wait={loadWait} pending={true} message="PC情報を読み込んでいます。" />
        </section>
      </main>
    );
  }

  if (notFound) {
    return (
      <main className="ledger-page ledger-narrow">
        <header className="ledger-header">
          <h1>PCが見つかりません</h1>
          <p className="ledger-description">
            指定された PC（{pcId || '-'}）は見つかりませんでした。管理番号をご確認のうえ、全PC一覧から再度選択してください。
          </p>
          <div className="ledger-actions">
            <PcListBackLink />
          </div>
        </header>
      </main>
    );
  }

  if (loadError || !pc) {
    return (
      <main className="ledger-page ledger-narrow">
        <header className="ledger-header">
          <h1>PC情報編集</h1>
          <div className="ledger-actions">
            <PcListBackLink />
          </div>
        </header>
        <section className="ledger-panel">
          <p role="alert" className="ledger-notice ledger-error">
            {loadError || 'PC詳細情報の取得に失敗しました。'}
          </p>
          <div className="ledger-actions">
            <button type="button" className="ledger-action" onClick={() => void fetchPc()}>
              再試行
            </button>
          </div>
        </section>
      </main>
    );
  }

  const isAdmin = session?.user?.role === 'Admin';
  const isOwner = !!session?.user?.id && session.user.id === pc.ownerId;
  const canEdit = isAdmin || (isOwner && pc.status === 'InUse');

  if (!canEdit) {
    return (
      <main className="ledger-page ledger-narrow">
        <header className="ledger-header">
          <h1>PC情報編集 - {pc.pcId}</h1>
          <div className="ledger-actions">
            <Link href={detailHref} className="ledger-action">
              PC詳細に戻る
            </Link>
            <PcListBackLink />
          </div>
        </header>
        <section className="ledger-panel">
          <p role="alert" className="ledger-notice ledger-error">
            このPCを編集する権限がありません。
          </p>
        </section>
      </main>
    );
  }

  const readonlyItems = [
    { label: '管理番号', value: pc.pcId },
    { label: 'PC種別', value: getPcTypeDisplay(pc.type) },
    { label: 'オーナー', value: pc.ownerName || '未割り当て' },
    { label: 'ステータス', value: getStatusDisplay(pc.status) },
    { label: '登録日時', value: formatDateTime(pc.createdAt) },
  ];

  return (
    <main className="ledger-page ledger-narrow">
      <header className="ledger-header">
        <h1>PC情報編集 - {pc.pcId}</h1>
        <p className="ledger-description">
          登録済みのPC基本情報・スペック情報を修正して保存できます。ターミナル出力から再抽出して反映することも可能です。
        </p>
        <div className="ledger-actions">
          <Link href={detailHref} className="ledger-action">
            PC詳細に戻る
          </Link>
          <PcListBackLink />
        </div>
      </header>

      <section className="ledger-panel">
        <h2>管理情報（変更不可）</h2>
        <div className="ledger-actions">
          <span className="ledger-badge">{getStatusDisplay(pc.status)}</span>
        </div>
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 m-0">
          {readonlyItems.map((item) => (
            <div key={item.label} className="border-b border-slate-200 pb-2">
              <dt className="text-xs font-semibold text-slate-600">{item.label}</dt>
              <dd className="mt-1 text-sm font-medium m-0">{formatSpecValue(item.value)}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="ledger-panel">
        <h2>スペックを自動再抽出（任意）</h2>
        <p className="ledger-description">
          PowerShellで次のコマンドを実行し、結果を貼り付けてください。取得できなかった項目の現在の入力値は保持されます。
        </p>
        <TerminalCommand command={SPEC_TERMINAL_COMMAND} />
        <div className="ledger-field">
          <label htmlFor="terminalOutput">ターミナルの実行結果（JSON）</label>
          <textarea
            {...fields.fieldProps('terminalOutput')}
            value={terminalOutput}
            onChange={(e) => setTerminalOutput(e.target.value)}
            rows={5}
            disabled={isExtracting || isSubmitting}
            placeholder="ここにコマンドの実行結果（JSON）を貼り付けてください"
          />
          <LedgerFieldError id="terminalOutput" message={fields.errors.terminalOutput} />
          <button
            type="button"
            className="ledger-action"
            onClick={handleExtract}
            disabled={isExtracting || isSubmitting}
            aria-busy={isExtracting}
          >
            {isExtracting ? '抽出中...' : 'スペックを抽出'}
          </button>
        </div>
        <OperationWait
          wait={extractionWait}
          pending={isExtracting}
          message="PCのスペックを抽出しています。"
        />
        {extractionMessage && (
          <p
            role={extractionMessage.type === 'error' ? 'alert' : 'status'}
            className={`ledger-notice ${
              extractionMessage.type === 'error' ? 'ledger-error' : 'ledger-success'
            }`}
          >
            {extractionMessage.text}
          </p>
        )}
      </section>

      <section className="ledger-panel">
        <h2>基本情報・スペック情報</h2>
        <p className="ledger-description">抽出結果は編集できます。* は必須項目です。</p>
        {saveSuccess ? (
          <p role="status" className="ledger-notice ledger-success">
            PC情報を更新しました。PC詳細画面へ移動します。
          </p>
        ) : (
          <form onSubmit={handleSubmit} noValidate>
            {specFields.map(({ id, label, requiredMessage }) => (
              <div className="ledger-field" key={id}>
                <label htmlFor={id}>
                  {label}
                  {requiredMessage && ' *'}
                </label>
                <input
                  {...fields.fieldProps(id, requiredMessage)}
                  type="text"
                  value={specs[id]}
                  required={Boolean(requiredMessage)}
                  disabled={isSubmitting}
                  onChange={(e) => setSpecs((prev) => ({ ...prev, [id]: e.target.value }))}
                />
                <LedgerFieldError id={id} message={fields.errors[id]} />
              </div>
            ))}
            <OperationWait
              wait={saveWait}
              pending={isSubmitting}
              message="PC情報を保存しています。"
            />
            {saveError && (
              <p role="alert" className="ledger-notice ledger-error">
                {saveError}
              </p>
            )}
            <div className="ledger-actions">
              <button
                type="submit"
                className="ledger-action ledger-primary"
                disabled={isSubmitting}
              >
                {isSubmitting ? '保存中...' : '変更を保存'}
              </button>
              <Link href={detailHref} className="ledger-action">
                キャンセル
              </Link>
            </div>
          </form>
        )}
      </section>
    </main>
  );
}
