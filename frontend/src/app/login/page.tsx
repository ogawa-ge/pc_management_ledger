'use client';

import { Suspense, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { signIn } from 'next-auth/react';

const LOGIN_FAILED_MESSAGE = 'ログインに失敗しました。しばらくしてから再度お試しください。';

function LoginErrorMessage() {
  const error = useSearchParams().get('error');
  if (!error) return null;
  return <p role="alert" className="ledger-notice ledger-error">{error === 'DomainNotAllowed'
    ? 'このアカウントではログインできません。会社のGoogleアカウントで再度お試しください。'
    : LOGIN_FAILED_MESSAGE}</p>;
}

export default function LoginPage() {
  const [failed, setFailed] = useState(false);
  const [pending, setPending] = useState(false);

  const login = async () => {
    setFailed(false);
    setPending(true);
    try {
      await signIn('google', { callbackUrl: '/pcs' });
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  };

  return (
    <main className="ledger-page ledger-login">
      <section className="ledger-panel">
        <header className="ledger-header">
          <h1>PC管理台帳</h1>
          <p className="ledger-description">会社のGoogleアカウントでログインしてください。</p>
        </header>
        {failed ? <p role="alert" className="ledger-notice ledger-error">{LOGIN_FAILED_MESSAGE}</p> : (
          <Suspense fallback={null}><LoginErrorMessage /></Suspense>
        )}
        <button type="button" className="ledger-action ledger-primary" onClick={login} disabled={pending}>
          Googleアカウントでログイン
        </button>
        <div role="status">{pending && <p>ログインを開始しています。</p>}</div>
        <p className="ledger-description">システムの利用規則に同意の上、ログインしてください。</p>
      </section>
    </main>
  );
}