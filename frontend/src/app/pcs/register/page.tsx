'use client';

import { useState, useEffect, useCallback, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import TerminalCommand from '@/components/terminal-command';
import PcListBackLink from '@/components/pc-list-back-link';
import ECSLoadingState, { useECSLoadingState } from '@/components/ecs-loading-state';
import { LedgerFieldError, useLedgerFieldErrors } from '@/components/ledger-field-error';
import { ApiError, getUsers, parseSpecs, registerPC } from '@/services/pc-api';
import { extractBiosSerialNumber } from '@/lib/bios-serial-number';
import type { User } from '@/types/user';

const terminalCommand = `$info = Get-ComputerInfo; $osCaption = (Get-CimInstance Win32_OperatingSystem | Select-Object -ExpandProperty Caption); $gpu = (Get-CimInstance Win32_VideoController | Select-Object -First 1 -ExpandProperty Name); $bios = (Get-CimInstance Win32_BIOS | Select-Object -ExpandProperty SerialNumber); $storageBytes = (Get-CimInstance Win32_DiskDrive | Measure-Object -Property Size -Sum).Sum; [PSCustomObject]@{WindowsProductName=$osCaption; WindowsVersion=$info.WindowsVersion; TotalPhysicalMemory=$info.CsTotalPhysicalMemory; BiosSerialNumber=$bios; ProcessorName=($info.CsProcessors | Select-Object -First 1 -ExpandProperty Name); GPUName=$gpu; Manufacturer=$info.CsManufacturer; Model=$info.CsModel; PCName=$info.CsName; StorageTotalBytes=$storageBytes} | ConvertTo-Json`;

const modelMessage = 'モデル名を入力してください。自動抽出で取得できなかった場合は手動で入力してください。';
const initialSpecs = { pcName: '', os: '', cpu: '', memory: '', storage: '', manufacturer: '', model: '', gpu: '' };
const specFields: ReadonlyArray<{ id: keyof typeof initialSpecs; label: string; required?: string }> = [
  { id: 'pcName', label: 'PC名', required: 'PC名を入力してください。' },
  { id: 'os', label: 'オペレーティングシステム', required: 'OSを入力してください。' },
  { id: 'cpu', label: 'CPU', required: 'CPUを入力してください。' },
  { id: 'memory', label: 'メモリ (GB)', required: 'メモリを入力してください。' },
  { id: 'storage', label: 'ストレージ (GB)', required: 'ストレージを入力してください。' },
  { id: 'manufacturer', label: 'メーカー' },
  { id: 'model', label: 'モデル名', required: modelMessage },
  { id: 'gpu', label: 'GPU' },
];

const serialNumberDescription = 'PC本体の底面ラベル等に記載された製造番号です。自動で取得できない場合は手入力してください。';
const serialNumberNotExtractedMessage = 'シリアル番号を自動取得できませんでした。PC本体の底面ラベル等を確認して入力してください。';

const formatCapacity =(value?: string | number | null) =>
  value != null && !Number.isNaN(Number(value)) ? Number(value).toFixed(1) : '';

function getUserLabel(user: User) {
  if (user.name && user.email) return `${user.name} (${user.email})`;
  if (user.name || user.email) return `${user.name || user.email} (${user.userId})`;
  return user.userId;
}

function OperationWait({ wait, pending, message }: {
  wait: ReturnType<typeof useECSLoadingState>;
  pending: boolean;
  message: string;
}) {
  return (
    <>
      <ECSLoadingState variant="inline" isLoading={wait.isLoading} status={wait.status} remainingSeconds={wait.remainingSeconds} />
      <div role="status">{pending && !wait.isLoading && <p className="ledger-notice">{message}</p>}</div>
    </>
  );
}

export default function PCRegisterPage() {
  const { data: session } = useSession();
  const router = useRouter();
  const userId = session?.user?.id;
  const isAdmin = session?.user?.role === 'Admin';
  const fields = useLedgerFieldErrors();
  const [specs, setSpecs] = useState(initialSpecs);
  const [serialNumber, setSerialNumber] = useState('');
  const [isSerialNumberNotExtracted, setIsSerialNumberNotExtracted] = useState(false);
  const [ownerId, setOwnerId] = useState('');
  const [users, setUsers] = useState<User[]>([]);
  const [userListStatus, setUserListStatus] = useState<'idle' | 'loading' | 'success' | 'empty' | 'error'>('idle');
  const [userListError, setUserListError] = useState('');
  const [registrationError, setRegistrationError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [terminalOutput, setTerminalOutput] = useState('');
  const [isExtracting, setIsExtracting] = useState(false);
  const [extractionError, setExtractionError] = useState('');
  const ownerWait = useECSLoadingState();
  const extractionWait = useECSLoadingState();
  const registrationWait = useECSLoadingState();
  const { onRetryStateChange: onOwnerRetry, setIsLoading: setOwnerWaiting } = ownerWait;

  const fetchUsers = useCallback(async () => {
    if (!userId || !isAdmin) return;
    setUserListStatus('loading');
    setUserListError('');
    setUsers([]);
    setOwnerId('');
    try {
      const candidates = await getUsers(userId, { onRetryStateChange: onOwnerRetry });
      setUsers(candidates);
      setUserListStatus(candidates.length ? 'success' : 'empty');
    } catch (error) {
      setUserListError(error instanceof ApiError && error.detail === 'start_timeout'
        ? 'オーナー候補の取得が時間内に完了しませんでした。時間をおいて再試行してください。'
        : 'オーナー候補を取得できませんでした。時間をおいて再試行してください。');
      setUserListStatus('error');
    } finally {
      setOwnerWaiting(false);
    }
  }, [userId, isAdmin, onOwnerRetry, setOwnerWaiting]);

  useEffect(() => { void fetchUsers(); }, [fetchUsers]);
  useEffect(() => {
    if (!submitSuccess) return;
    const timer = setTimeout(() => router.push('/pcs'), 2000);
    return () => clearTimeout(timer);
  }, [submitSuccess, router]);

  const handleExtract = async () => {
    setExtractionError('');
    fields.clearError('terminalOutput');
    if (!terminalOutput.trim()) {
      fields.setError('terminalOutput', 'ターミナルの実行結果を貼り付けてください。');
      return;
    }
    let parsedTerminalOutput: unknown;
    try {
      parsedTerminalOutput = JSON.parse(terminalOutput);
    } catch {
      fields.setError('terminalOutput', '貼り付けた内容をJSONとして読み取れません。実行結果を貼り直してください。');
      return;
    }

    // シリアル番号は外部AI（Gemini API）の抽出結果を使わず、貼り付け内容から画面側で直接読み取る（Issue #36）
    const extractedSerialNumber = extractBiosSerialNumber(parsedTerminalOutput);
    if (extractedSerialNumber) {
      setSerialNumber(extractedSerialNumber);
      fields.clearError('serialNumber');
    }
    setIsSerialNumberNotExtracted(!extractedSerialNumber);

    setIsExtracting(true);
    try {
      const result = await parseSpecs(terminalOutput, { onRetryStateChange: extractionWait.onRetryStateChange });
      if ('error' in result) {
        setExtractionError(result.retriesExhausted
          ? '自動抽出を再試行しましたが完了しませんでした。PC情報を手動で入力してください。'
          : '自動抽出に失敗しました。再度抽出するか、PC情報を手動で入力してください。');
        return;
      }
      const model = String(result.model ?? '');
      setSpecs({
        pcName: String(result.pcName ?? ''), os: String(result.os ?? ''), cpu: String(result.cpu ?? ''),
        memory: formatCapacity(result.memory), storage: formatCapacity(result.storage),
        manufacturer: String(result.manufacturer ?? ''), model, gpu: String(result.gpu ?? ''),
      });
      for (const { id } of specFields) fields.clearError(id);
      if (!model.trim()) fields.setError('model', modelMessage);
    } catch (error) {
      setExtractionError(error instanceof ApiError && error.detail === 'start_timeout'
        ? '自動抽出が時間内に完了しませんでした。PC情報を手動で入力してください。'
        : '自動抽出に失敗しました。再度抽出するか、PC情報を手動で入力してください。');
    } finally {
      extractionWait.setIsLoading(false);
      setIsExtracting(false);
    }
  };

  const hasValidOwner = users.some((user) => user.userId === ownerId);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (isSubmitting || submitSuccess) return;
    setRegistrationError('');
    const selectedOwnerId = isAdmin ? ownerId : userId;
    if (isAdmin && !hasValidOwner) {
      fields.setError('ownerId', '有効なオーナー候補を選択してください。');
      return;
    }
    if (!selectedOwnerId) {
      setRegistrationError('登録先を確認できませんでした。ログイン状態を確認してください。');
      return;
    }
    const model = specs.model.trim();
    if (!model) {
      fields.setError('model', modelMessage);
      return;
    }

    setIsSubmitting(true);
    try {
      const trimmedSerialNumber = serialNumber.trim();
      await registerPC(selectedOwnerId, {
        ...specs,
        model,
        ...(trimmedSerialNumber ? { serialNumber: trimmedSerialNumber } : {}),
      }, 'N', userId, {
        onRetryStateChange: registrationWait.onRetryStateChange,
      });
      setSubmitSuccess(true);
    } catch (error) {
      let message = 'PCを登録できませんでした。時間をおいて再度お試しください。';
      if (error instanceof ApiError) {
        if (error.status === 404) {
          setOwnerId('');
          setUserListStatus('error');
          setUserListError('オーナー候補が変更されました。再試行して最新の候補を取得してください。');
          message = '登録先のユーザーを確認できませんでした。';
        } else if (error.status === 409 && error.detail === 'duplicate_serial_number') {
          message = `このシリアル番号は既に管理番号 ${error.existingPcId ?? '（不明）'} のPCとして登録されています。シリアル番号を確認してください。`;
          fields.setError('serialNumber', 'このシリアル番号は既に登録されています。');
        } else if (error.status === 401 || error.status === 403) {
          message = '登録する権限がありません。ログイン状態を確認してください。';
        } else if (error.detail === 'start_timeout') {
          message = '登録処理が時間内に完了しませんでした。再操作の前に全PC一覧で登録結果を確認してください。';
        }
      }
      setRegistrationError(message);
    } finally {
      registrationWait.setIsLoading(false);
      setIsSubmitting(false);
    }
  };

  return (
    <main className="ledger-page ledger-narrow">
      <header className="ledger-header">
        <h1>PC登録</h1>
        <p className="ledger-description">PCのスペックを抽出するか、手動で入力して登録できます。</p>
        <PcListBackLink />
      </header>
      <section className="ledger-panel">
        <h2>スペックを自動抽出</h2>
        <p className="ledger-description">PowerShellで次のコマンドを実行し、結果を貼り付けてください。手動で入力する場合はこの手順を省略できます。</p>
        <TerminalCommand command={terminalCommand} />
        <div className="ledger-field">
          <label htmlFor="terminalOutput">ターミナルの実行結果（JSON）</label>
          <textarea {...fields.fieldProps('terminalOutput')} value={terminalOutput}
            onChange={(event) => setTerminalOutput(event.target.value)} rows={6} />
          <LedgerFieldError id="terminalOutput" message={fields.errors.terminalOutput} />
          <button type="button" className="ledger-action" onClick={handleExtract} disabled={isExtracting}>スペックを抽出</button>
        </div>
        <OperationWait wait={extractionWait} pending={isExtracting} message="PCのスペックを抽出しています。" />
        {extractionError && <p role="alert" className="ledger-notice ledger-error">{extractionError}</p>}
      </section>
      <section className="ledger-panel">
        <h2>PC情報入力</h2>
        <p className="ledger-description">抽出結果は編集できます。* は必須項目です。</p>
        {submitSuccess ? (
          <p role="status" className="ledger-notice ledger-success">PCの登録が完了しました。全PC一覧へ移動します。</p>
        ) : (
          <form onSubmit={handleSubmit}>
            {isAdmin ? (
              <div className="ledger-field">
                <label htmlFor="ownerId">オーナー（代理登録先） *</label>
                <select {...fields.fieldProps('ownerId', 'オーナー候補を選択してください。')} value={ownerId}
                  onChange={(event) => setOwnerId(event.target.value)} required disabled={userListStatus !== 'success' || isSubmitting}>
                  <option value="">オーナーを選択してください</option>
                  {users.map((user) => <option key={user.userId} value={user.userId}>{getUserLabel(user)}</option>)}
                </select>
                <LedgerFieldError id="ownerId" message={fields.errors.ownerId} />
                <OperationWait wait={ownerWait} pending={userListStatus === 'loading'} message="オーナー候補を取得しています。" />
                {userListStatus === 'empty' && <p role="status">登録済みのオーナー候補がいません。</p>}
                {userListStatus === 'error' && (
                  <>
                    <p role="alert" className="ledger-error">{userListError}</p>
                    <button type="button" className="ledger-action" onClick={fetchUsers} disabled={isSubmitting}>候補取得を再試行</button>
                  </>
                )}
              </div>
            ) : session?.user && (
              <div className="ledger-field">
                <label htmlFor="selfOwner">オーナー（本人）</label>
                <input id="selfOwner" value={session.user.name && session.user.email
                  ? `${session.user.name} (${session.user.email})`
                  : session.user.name || session.user.email || userId || ''} disabled />
              </div>
            )}
            {specFields.map(({ id, label, required }) => (
              <div className="ledger-field" key={id}>
                <label htmlFor={id}>{label}{required && ' *'}</label>
                <input {...fields.fieldProps(id, required)} value={specs[id]} required={Boolean(required)}
                  pattern={id === 'model' ? '.*\\S.*' : undefined}
                  onChange={(event) => setSpecs({ ...specs, [id]: event.target.value })} />
                <LedgerFieldError id={id} message={fields.errors[id]} />
              </div>
            ))}
            <div className="ledger-field">
              <label htmlFor="serialNumber">シリアル番号</label>
              <input {...fields.fieldProps('serialNumber')} value={serialNumber}
                aria-describedby={['serialNumber-description', fields.errors.serialNumber && 'serialNumber-error']
                  .filter(Boolean).join(' ')}
                onChange={(event) => {
                  setSerialNumber(event.target.value);
                  setIsSerialNumberNotExtracted(false);
                }} />
              <p id="serialNumber-description" className="ledger-description">{serialNumberDescription}</p>
              <div role="status">
                {isSerialNumberNotExtracted && <p className="ledger-notice">{serialNumberNotExtractedMessage}</p>}
              </div>
              <LedgerFieldError id="serialNumber" message={fields.errors.serialNumber} />
            </div>
            <OperationWait wait={registrationWait} pending={isSubmitting} message="PCを登録しています。" />
            {registrationError && <p role="alert" className="ledger-notice ledger-error">{registrationError}</p>}
            <button type="submit" className="ledger-action ledger-primary"
              disabled={isSubmitting || (isAdmin && (userListStatus !== 'success' || !hasValidOwner))}>PCを登録</button>
          </form>
        )}
      </section>
    </main>
  );
}