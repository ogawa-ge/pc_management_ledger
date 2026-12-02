'use client';

import React, { useState, useEffect, useCallback } from 'react';
import type { RetryState } from '@/services/pc-api';
import './ecs-loading-state.css';

interface ECSLoadingStateProps {
  /**
   * ローディングが表示されるかどうか
   */
  isLoading: boolean;
  /**
   * カスタムメッセージ（デフォルト: "ECS起動中..."）
   */
  message?: string;
  /**
   * フェードアウトのアニメーション時間（ミリ秒）
   */
  fadeOutDuration?: number;
  /**
   * バックグラウンドの透明度（0-1）
   */
  backdropOpacity?: number;
  status?: 'starting' | 'processing' | 'timeout';
  remainingSeconds?: number;
  onCancel?: () => void;
  onRetry?: () => void;
  variant?: 'overlay' | 'inline';
}

/**
 * ECS コールドスタート時のローディング UI コンポーネント
 *
 * ECS タスクの起動に時間がかかる場合、このコンポーネントを使用して
 * ユーザーに対して適切なローディング表示を行い、待機時間をハンドリングします。
 */
export const ECSLoadingState: React.FC<ECSLoadingStateProps> = ({
  isLoading,
  message = 'ECS起動中...',
  fadeOutDuration = 300,
  backdropOpacity = 0.7,
  status = 'starting',
  remainingSeconds,
  onCancel,
  onRetry,
  variant = 'overlay',
}) => {
  const [shouldRender, setShouldRender] = useState(isLoading);
  const [isVisible, setIsVisible] = useState(isLoading);

  useEffect(() => {
    if (variant === 'inline') return;
    if (isLoading) {
      setShouldRender(true);
      // アニメーションを再トリガーするため、わずかな遅延後に表示
      const timer = setTimeout(() => setIsVisible(true), 10);
      return () => clearTimeout(timer);
    } else {
      // フェードアウトアニメーション
      setIsVisible(false);
      const timer = setTimeout(() => {
        setShouldRender(false);
      }, fadeOutDuration);
      return () => clearTimeout(timer);
    }
  }, [isLoading, fadeOutDuration, variant]);

  if (variant === 'inline') {
    return (
      <div>
        <div role="status">
          {isLoading && status !== 'timeout' && (
            <p className="ecs-loading-inline-message">
              {status === 'processing'
                ? 'バックエンドで処理中です。完了まで自動的に再試行します。'
                : 'バックエンドを起動しています。しばらくお待ちください。'}
            </p>
          )}
        </div>
        {isLoading && status !== 'timeout' && remainingSeconds !== undefined && (
          <p className="ecs-loading-inline-countdown" aria-hidden="true">
            自動待機の残り: {remainingSeconds}秒
          </p>
        )}
      </div>
    );
  }

  if (!shouldRender) {
    return null;
  }

  return (
    <div
      className={`ecs-loading-overlay ${isVisible ? 'visible' : ''}`}
      style={{ '--backdrop-opacity': backdropOpacity } as React.CSSProperties}
    >
      <div className="ecs-loading-container">
        {/* スピナー */}
        <div className="ecs-spinner">
          <div className="spinner-circle"></div>
          <div className="spinner-circle"></div>
          <div className="spinner-circle"></div>
        </div>

        {/* メッセージ */}
        <p className="ecs-loading-message">
          {status === 'timeout' ? 'バックエンドを起動できませんでした' : message}
        </p>

        {/* サブテキスト */}
        <p className="ecs-loading-submessage">
          {status === 'timeout'
            ? '操作は完了していません。安全に再試行できます。'
            : status === 'processing'
              ? '同じ操作を処理中です。完了まで自動的に再試行します。'
              : '初回アクセス時は起動に数十秒から数分かかる場合があります'}
        </p>
        {status !== 'timeout' && remainingSeconds !== undefined && (
          <p className="ecs-loading-countdown">自動待機の残り: {remainingSeconds}秒</p>
        )}

        {/* プログレスバー */}
        <div className="ecs-progress-bar">
          <div className="progress-fill"></div>
        </div>
        <div className="ecs-loading-actions">
          {status === 'timeout' && onRetry && <button onClick={onRetry}>再試行</button>}
          {status !== 'timeout' && onCancel && <button onClick={onCancel}>キャンセル</button>}
        </div>
      </div>
    </div>
  );
};

/**
 * ECS ローディング状態フック
 *
 * ECS 起動プロセスのローディング状態を管理するカスタムフック
 */
export const useECSLoadingState = (initialState: boolean = false) => {
  const [isLoading, setIsLoading] = useState(initialState);
  const [status, setStatus] = useState<'starting' | 'processing' | 'timeout'>('starting');
  const [remainingSeconds, setRemainingSeconds] = useState(180);

  const startLoading = () => setIsLoading(true);
  const stopLoading = () => setIsLoading(false);
  const onRetryStateChange = useCallback((retry: RetryState) => {
    if (retry.status === 'idle' || retry.status === 'timeout') {
      setIsLoading(false);
      return;
    }
    setStatus(retry.status);
    setRemainingSeconds(retry.remainingSeconds);
    setIsLoading(true);
  }, []);

  return {
    isLoading,
    setIsLoading,
    startLoading,
    stopLoading,
    status,
    setStatus,
    remainingSeconds,
    setRemainingSeconds,
    onRetryStateChange,
  };
};

export default ECSLoadingState;
