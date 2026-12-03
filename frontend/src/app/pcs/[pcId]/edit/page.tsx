'use client';

import React, { useState, useEffect, useCallback, useRef } from 'react';
import Link from 'next/link';
import { useParams, useRouter } from 'next/navigation';
import { useSession } from 'next-auth/react';
import { PC } from '@/types/pc';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import TerminalCommand from '@/components/terminal-command';
import ECSLoadingState, { useECSLoadingState } from '@/components/ecs-loading-state';
import { ApiError, PcSpecsError, getPCById, parseSpecs, updatePC } from '@/services/pc-api';
import { SPEC_TERMINAL_COMMAND } from '@/lib/spec-terminal-command';
import { formatSpecValue, getPcTypeDisplay, getStatusColor, getStatusDisplay } from '@/lib/utils';

const INPUT_CLASS =
  'flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50';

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

export default function PcEditPage() {
  const params = useParams<{ pcId: string | string[] }>();
  const rawPcId = params?.pcId;
  const pcId = Array.isArray(rawPcId) ? rawPcId[0] : rawPcId;

  const { data: session, status: sessionStatus } = useSession();
  const router = useRouter();
  const ecsLoading = useECSLoadingState();
  const redirectTimerRef = useRef<number | null>(null);

  const [pc, setPc] = useState<PC | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  // 編集対象9項目（必須7項目 + 任意2項目）
  const [pcName, setPcName] = useState('');
  const [os, setOs] = useState('');
  const [cpu, setCpu] = useState('');
  const [memory, setMemory] = useState('');
  const [storage, setStorage] = useState('');
  const [model, setModel] = useState('');
  const [serialNumber, setSerialNumber] = useState('');
  const [manufacturer, setManufacturer] = useState('');
  const [gpu, setGpu] = useState('');

  // 貼り付け入力欄とスペック再抽出状態
  const [terminalOutput, setTerminalOutput] = useState('');
  const [isExtracting, setIsExtracting] = useState(false);
  const [extractionMessage, setExtractionMessage] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);

  // 保存状態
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

  const syncRetryState = useCallback(
    (retry: { status: 'idle' | 'starting' | 'processing' | 'timeout'; remainingSeconds: number }) => {
      ecsLoading.setStatus(retry.status === 'idle' ? 'starting' : retry.status);
      ecsLoading.setRemainingSeconds(retry.remainingSeconds);
      ecsLoading.setIsLoading(retry.status !== 'idle');
    },
    [],
  );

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
      const data = await getPCById(pcId, { onRetryStateChange: syncRetryState });
      setPc(data);
      setPcName(data.pcName ?? '');
      setOs(data.os ?? '');
      setCpu(data.cpu ?? '');
      setMemory(data.memory ?? '');
      setStorage(data.storage ?? '');
      setModel(data.model ?? '');
      setSerialNumber(data.serialNumber ?? '');
      setManufacturer(data.manufacturer ?? '');
      setGpu(data.gpu ?? '');
    } catch (err) {
      ecsLoading.setIsLoading(false);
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
          setLoadError('PC詳細情報の取得に失敗しました。サーバーに一時的に接続できません。');
        }
      } else {
        setLoadError('PC詳細情報の取得に失敗しました。サーバーに一時的に接続できません。');
      }
    } finally {
      setLoading(false);
    }
  }, [pcId, syncRetryState]);

  useEffect(() => {
    if (sessionStatus === 'authenticated') {
      fetchPc();
    }
  }, [sessionStatus, fetchPc]);

  const handleExtract = async () => {
    setExtractionMessage(null);

    if (!terminalOutput.trim()) {
      setExtractionMessage({
        type: 'error',
        text: '貼り付け欄が空です。ターミナルの実行結果を貼り付けてください。',
      });
      return;
    }

    let parsedJson: unknown;
    try {
      parsedJson = JSON.parse(terminalOutput);
    } catch {
      setExtractionMessage({
        type: 'error',
        text: '貼り付けた内容がJSONとして解析できません。正しい形式で貼り付けてください。',
      });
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
      const result = await parseSpecs(terminalOutput, { onRetryStateChange: syncRetryState });

      if ('error' in result) {
        const errorResult = result as PcSpecsError;
        setExtractionMessage({
          type: 'error',
          text: errorResult.retriesExhausted
            ? `AIによる自動抽出に失敗しました（${errorResult.error}）。3回再試行しましたが失敗したため、以下のフォームに手動で入力してください。`
            : `AIによる自動抽出に失敗しました（${errorResult.error}）。`,
        });
        return;
      }

      // 抽出できた非空項目のみ上書きし、取得できなかった項目の既存入力値は保持する
      const nextPcName = normalizeTextSpec(result.pcName);
      const nextOs = normalizeTextSpec(result.os);
      const nextCpu = normalizeTextSpec(result.cpu);
      const nextMemory = normalizeDecimalSpec(result.memory);
      const nextStorage = normalizeDecimalSpec(result.storage);
      const nextManufacturer = normalizeTextSpec(result.manufacturer);
      const nextModel = normalizeTextSpec(result.model);
      const nextGpu = normalizeTextSpec(result.gpu);

      if (nextPcName) setPcName(nextPcName);
      if (nextOs) setOs(nextOs);
      if (nextCpu) setCpu(nextCpu);
      if (nextMemory) setMemory(nextMemory);
      if (nextStorage) setStorage(nextStorage);
      if (nextManufacturer) setManufacturer(nextManufacturer);
      if (nextModel) setModel(nextModel);
      if (nextGpu) setGpu(nextGpu);
      if (extractedSerial) setSerialNumber(extractedSerial);

      setExtractionMessage({
        type: 'success',
        text: 'スペック情報をフォームに反映しました。内容を確認・調整のうえ保存してください。',
      });
    } catch (err) {
      ecsLoading.setIsLoading(false);
      console.error('スペック抽出エラー:', err);
      setExtractionMessage({
        type: 'error',
        text:
          err instanceof ApiError && err.detail === 'start_timeout'
            ? err.message
            : 'AIによる自動抽出中に通信エラーが発生しました。手動で入力してください。',
      });
    } finally {
      setIsExtracting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pc || !session?.user?.id || isSubmitting) return;

    const requiredEntries: Array<{ label: string; value: string }> = [
      { label: 'PC名', value: pcName.trim() },
      { label: 'OS', value: os.trim() },
      { label: 'CPU', value: cpu.trim() },
      { label: 'メモリ', value: memory.trim() },
      { label: 'ストレージ', value: storage.trim() },
      { label: 'モデル', value: model.trim() },
      { label: 'シリアル番号', value: serialNumber.trim() },
    ];
    const missingLabels = requiredEntries.filter((entry) => !entry.value).map((entry) => entry.label);
    if (missingLabels.length > 0) {
      setSaveError(`必須項目が入力されていません: ${missingLabels.join(', ')}`);
      return;
    }

    setIsSubmitting(true);
    setSaveError(null);
    setSaveSuccess(false);

    try {
      const updated = await updatePC(
        pc.pcId,
        {
          pcName: pcName.trim(),
          os: os.trim(),
          cpu: cpu.trim(),
          memory: memory.trim(),
          storage: storage.trim(),
          model: model.trim(),
          serialNumber: serialNumber.trim(),
          manufacturer: manufacturer.trim() || null,
          gpu: gpu.trim() || null,
        },
        session.user.id,
        { onRetryStateChange: syncRetryState },
      );

      setPc(updated);
      setSaveSuccess(true);
      redirectTimerRef.current = window.setTimeout(() => {
        router.push(`/pcs/${encodeURIComponent(pc.pcId)}`);
      }, 1500);
    } catch (err) {
      ecsLoading.setIsLoading(false);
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
          setSaveError('PC情報の更新に失敗しました。サーバーに一時的に接続できません。');
        }
      } else {
        setSaveError('PC情報の更新に失敗しました。サーバーに一時的に接続できません。');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (sessionStatus === 'loading' || loading) {
    return (
      <>
        <ECSLoadingState
          isLoading={ecsLoading.isLoading}
          status={ecsLoading.status}
          remainingSeconds={ecsLoading.remainingSeconds}
        />
        <div className="p-8 text-center">読み込み中です...</div>
      </>
    );
  }

  if (sessionStatus === 'unauthenticated') {
    return null;
  }

  if (notFound) {
    return (
      <div className="container mx-auto max-w-2xl p-8 text-center space-y-4">
        <h1 className="text-2xl font-bold text-gray-900">PCが見つかりません</h1>
        <p className="text-gray-600">
          指定された PC（{pcId || '-'}）は見つかりませんでした。管理番号をご確認のうえ、一覧から再度選択してください。
        </p>
        <div>
          <Link href="/pcs">
            <Button variant="outline" className="">
              PC一覧に戻る
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  if (loadError || !pc) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[50vh] space-y-4 p-8 text-center">
        <p className="text-red-600 font-medium">{loadError || 'PC詳細情報の取得に失敗しました。'}</p>
        <div className="flex gap-3">
          <Button
            onClick={() => fetchPc()}
            variant="outline"
            className="border-red-600 text-red-600 hover:bg-red-50"
          >
            再試行
          </Button>
          <Link href="/pcs">
            <Button variant="outline" className="">
              PC一覧に戻る
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const isAdmin = session?.user?.role === 'Admin';
  const isOwner = !!session?.user?.id && session.user.id === pc.ownerId;
  const canEdit = isAdmin || (isOwner && pc.status === 'InUse');

  if (!canEdit) {
    return (
      <div className="container mx-auto max-w-2xl p-8 text-center space-y-4">
        <h1 className="text-2xl font-bold text-gray-900">PC情報の編集 - {pc.pcId}</h1>
        <p role="alert" className="text-red-600 font-medium">
          このPCを編集する権限がありません。
        </p>
        <div>
          <Link href={`/pcs/${encodeURIComponent(pc.pcId)}`}>
            <Button variant="outline" className="">
              PC詳細に戻る
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  const detailHref = `/pcs/${encodeURIComponent(pc.pcId)}`;
  const readonlyItems = [
    { label: '管理番号', value: pc.pcId },
    { label: 'PC種別', value: getPcTypeDisplay(pc.type) },
    { label: 'オーナー', value: pc.ownerName || '未割り当て' },
    { label: 'ステータス', value: getStatusDisplay(pc.status) },
    { label: '登録日時', value: formatDateTime(pc.createdAt) },
  ];

  return (
    <>
      <ECSLoadingState
        isLoading={ecsLoading.isLoading}
        status={ecsLoading.status}
        remainingSeconds={ecsLoading.remainingSeconds}
      />
      <div className="container mx-auto max-w-4xl p-6 space-y-6">
        <div className="flex flex-wrap justify-between items-center gap-4">
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-bold text-gray-900">PC情報編集 - {pc.pcId}</h1>
            <span
              className={`px-3 py-1 inline-flex text-sm leading-5 font-semibold rounded-full ${getStatusColor(
                pc.status,
              )}`}
            >
              {getStatusDisplay(pc.status)}
            </span>
          </div>
          <Link href={detailHref}>
            <Button variant="outline" className="" disabled={isSubmitting}>
              PC詳細に戻る
            </Button>
          </Link>
        </div>

        <Card className="">
          <CardHeader className="">
            <CardTitle className="text-xl">管理情報（変更不可）</CardTitle>
          </CardHeader>
          <CardContent className="">
            <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {readonlyItems.map((item) => (
                <div key={item.label} className="border-b border-gray-100 pb-2">
                  <dt className="text-xs font-medium text-gray-500">{item.label}</dt>
                  <dd className="mt-1 text-sm font-medium text-gray-900">{formatSpecValue(item.value)}</dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>

        <Card className="">
          <CardHeader className="">
            <CardTitle className="text-xl">ターミナル出力からスペック再抽出（任意）</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="text-sm text-gray-600">
              以下のコマンドを PowerShell に貼り付けて実行し、出力された JSON を貼り付けるとスペック情報を自動入力できます（取得できなかった項目の現在の入力値は保持されます）。
            </p>
            <TerminalCommand command={SPEC_TERMINAL_COMMAND} />
            <div className="space-y-2">
              <Label htmlFor="terminalOutput" className="block">
                ターミナル実行結果（JSON）
              </Label>
              <Textarea
                id="terminalOutput"
                value={terminalOutput}
                onChange={(e) => setTerminalOutput(e.target.value)}
                rows={5}
                disabled={isExtracting || isSubmitting}
                placeholder="ここにコマンドの実行結果（JSON）を貼り付けてください"
                className="font-mono"
              />
            </div>
            <div className="flex items-center gap-3">
              <Button
                type="button"
                onClick={handleExtract}
                disabled={isExtracting || isSubmitting}
                aria-busy={isExtracting}
                className=""
              >
                {isExtracting ? '抽出中...' : 'スペックを抽出'}
              </Button>
            </div>
            {extractionMessage && (
              <div
                role="alert"
                aria-live="polite"
                className={`p-3 rounded text-sm ${
                  extractionMessage.type === 'success'
                    ? 'bg-green-100 text-green-800'
                    : 'bg-red-100 text-red-800'
                }`}
              >
                {extractionMessage.text}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="">
          <CardHeader className="">
            <CardTitle className="text-xl">基本情報・スペック情報</CardTitle>
          </CardHeader>
          <CardContent className="">
            {saveSuccess && (
              <div role="status" className="p-3 mb-4 rounded text-sm bg-green-100 text-green-800">
                PC情報を更新しました。PC詳細画面へ戻ります...
              </div>
            )}
            {saveError && (
              <div role="alert" className="p-3 mb-4 rounded text-sm bg-red-100 text-red-800">
                {saveError}
              </div>
            )}
            <form onSubmit={handleSubmit} noValidate className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <Label htmlFor="pcName" className="block mb-1">
                    PC名 <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="pcName"
                    type="text"
                    value={pcName}
                    onChange={(e) => setPcName(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="os" className="block mb-1">
                    OS <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="os"
                    type="text"
                    value={os}
                    onChange={(e) => setOs(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="cpu" className="block mb-1">
                    CPU <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="cpu"
                    type="text"
                    value={cpu}
                    onChange={(e) => setCpu(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="memory" className="block mb-1">
                    メモリ (GB) <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="memory"
                    type="text"
                    value={memory}
                    onChange={(e) => setMemory(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="storage" className="block mb-1">
                    ストレージ (GB) <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="storage"
                    type="text"
                    value={storage}
                    onChange={(e) => setStorage(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="model" className="block mb-1">
                    モデル <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="model"
                    type="text"
                    value={model}
                    onChange={(e) => setModel(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="serialNumber" className="block mb-1">
                    シリアル番号 <span className="text-red-600">*</span>
                  </Label>
                  <input
                    id="serialNumber"
                    type="text"
                    value={serialNumber}
                    onChange={(e) => setSerialNumber(e.target.value)}
                    disabled={isSubmitting}
                    required
                    className={INPUT_CLASS}
                  />
                </div>
                <div>
                  <Label htmlFor="manufacturer" className="block mb-1">
                    メーカー
                  </Label>
                  <input
                    id="manufacturer"
                    type="text"
                    value={manufacturer}
                    onChange={(e) => setManufacturer(e.target.value)}
                    disabled={isSubmitting}
                    className={INPUT_CLASS}
                  />
                </div>
                <div className="sm:col-span-2">
                  <Label htmlFor="gpu" className="block mb-1">
                    GPU
                  </Label>
                  <input
                    id="gpu"
                    type="text"
                    value={gpu}
                    onChange={(e) => setGpu(e.target.value)}
                    disabled={isSubmitting}
                    className={INPUT_CLASS}
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Button type="submit" disabled={isSubmitting || saveSuccess} className="">
                  {isSubmitting ? '保存中...' : '変更を保存'}
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  disabled={isSubmitting}
                  onClick={() => router.push(detailHref)}
                  className=""
                >
                  キャンセル
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
