import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ApiClient } from './api/client';
import type { Principal, Schema } from './api/types';
import { Empty, ErrorNotice } from './components';
import { useRoute } from './hooks';
import { IncidentList, NewAnalysis, AgentCatalog } from './pages';
import { IncidentDetail } from './IncidentDetail';
import { StreamLab, StreamRun } from './StreamLab';
import { Operations } from './Operations';
import { NavIcon } from './Icons';
import { Comparison } from './Comparison';
import { AssetList, AssetWorkspace } from './Assets';

export type Session = { api: ApiClient; principal: Principal; health: Schema['Readiness'] };

/** `canovatwin-api demo` opens the panel with its key in the URL fragment. */
export function accessKeyFromHash(hash: string) {
  return /^#access=([A-Za-z0-9_-]{32,256})$/.exec(hash)?.[1];
}

/** Drop the key from the address bar and history before anything else renders it. */
function dropLaunchKey() {
  window.history.replaceState(
    null,
    '',
    `${window.location.pathname}${window.location.search}#/operations`,
  );
  window.dispatchEvent(new HashChangeEvent('hashchange'));
}

export function App() {
  const [session, setSession] = useState<Session>();
  const [expired, setExpired] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [launchKey, setLaunchKey] = useState(() => accessKeyFromHash(window.location.hash));
  const current = useRef<ApiClient | undefined>(undefined);
  useEffect(() => {
    if (launchKey) dropLaunchKey();
  }, [launchKey]);
  useEffect(() => {
    // A launch link pasted into an open tab changes only the hash: no reload happens.
    const relaunch = () => {
      const key = accessKeyFromHash(window.location.hash);
      if (!key) return;
      dropLaunchKey();
      current.current?.close();
      current.current = undefined;
      setSession(undefined);
      setExpired(false);
      setLaunchKey(key);
    };
    window.addEventListener('hashchange', relaunch);
    return () => window.removeEventListener('hashchange', relaunch);
  }, []);
  const route = useRoute();
  const routePath = route.split('?')[0];
  const compareParams = new URLSearchParams(route.split('?')[1] ?? '');
  const selectedAsset =
    new URLSearchParams(route.includes('?') ? route.slice(route.indexOf('?') + 1) : '').get(
      'asset',
    ) ?? undefined;
  let assetId: string | undefined;
  try {
    const match = /^\/assets\/(.+)$/.exec(routePath ?? '');
    if (match?.[1]) assetId = decodeURIComponent(match[1]);
  } catch {
    /* Invalid encoded routes render the normal not-found page. */
  }
  const logout = () => {
    current.current?.close();
    current.current = undefined;
    setSession(undefined);
  };
  useEffect(() => () => current.current?.close(), []);
  const connect = (next: Session) => {
    current.current = next.api;
    setExpired(false);
    setSession(next);
  };
  const unauthorized = () => {
    logout();
    setExpired(true);
  };
  useEffect(() => {
    setMenuOpen(false);
    if (session) document.querySelector<HTMLHeadingElement>('main h1')?.focus();
  }, [route, session]);
  if (!session)
    return (
      <Login
        key={launchKey ?? 'manual'}
        onConnect={connect}
        onUnauthorized={unauthorized}
        expired={expired}
        initialKey={expired ? undefined : launchKey}
      />
    );
  const incident = /^\/incidents\/([A-Za-z0-9_-]{1,100})$/.exec(route)?.[1];
  const streamRun = /^\/stream\/([A-Za-z0-9_-]{1,100})$/.exec(route)?.[1];
  const page =
    routePath === '/operations' ? (
      <Operations api={session.api} />
    ) : routePath === '/compare' ? (
      <Comparison
        key={route}
        api={session.api}
        initialBaseline={compareParams.get('baseline') ?? ''}
        initialCandidate={compareParams.get('candidate') ?? ''}
      />
    ) : routePath === '/assets' ? (
      <AssetList api={session.api} />
    ) : assetId ? (
      <AssetWorkspace key={assetId} session={session} id={assetId} />
    ) : routePath === '/stream' ? (
      <StreamLab
        key={selectedAsset ?? 'default-stream'}
        session={session}
        initialAsset={selectedAsset}
      />
    ) : streamRun ? (
      <StreamRun session={session} id={streamRun} />
    ) : routePath === '/new' ? (
      <NewAnalysis
        key={selectedAsset ?? 'default-analysis'}
        session={session}
        initialAsset={selectedAsset}
      />
    ) : route === '/agents' ? (
      <AgentCatalog api={session.api} />
    ) : incident ? (
      <IncidentDetail key={incident} session={session} id={incident} />
    ) : route === '/incidents' ? (
      <IncidentList api={session.api} />
    ) : (
      <Empty>
        Bu sayfa bulunamadı. <a href="#/incidents">Olay listesine dön</a>
      </Empty>
    );
  return (
    <div className="app-shell">
      <a
        className="skip"
        href="#main"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById('main')?.focus();
        }}
      >
        İçeriğe geç
      </a>
      <aside className={`sidebar${menuOpen ? ' open' : ''}`}>
        <div className="sidebar-head">
          <a href="#/operations" className="brand">
            <span className="brand-mark" aria-hidden="true">
              CX
            </span>
            <span>
              CanovaTwin <b>X</b>
              <small>İnceleme paneli</small>
            </span>
          </a>
          <button
            type="button"
            className="secondary menu-toggle"
            aria-expanded={menuOpen}
            aria-controls="main-navigation"
            onClick={() => setMenuOpen((open) => !open)}
          >
            {menuOpen ? 'Kapat' : 'Menü'}
          </button>
        </div>
        <p className="sidebar-caption">ÇALIŞMA ALANI</p>
        <nav id="main-navigation" aria-label="Ana gezinme">
          <a href="#/operations" aria-current={routePath === '/operations' ? 'page' : undefined}>
            <NavIcon name="operations" />
            Operasyon merkezi
          </a>
          <a href="#/assets" aria-current={routePath?.startsWith('/assets') ? 'page' : undefined}>
            <NavIcon name="assets" />
            Ekipmanlar
          </a>
          <a href="#/incidents" aria-current={route.startsWith('/incidents') ? 'page' : undefined}>
            <NavIcon name="incidents" />
            Olay incelemeleri
          </a>
          <a href="#/new" aria-current={routePath === '/new' ? 'page' : undefined}>
            <NavIcon name="new" />
            Yeni analiz
          </a>
          <a href="#/stream" aria-current={route.startsWith('/stream') ? 'page' : undefined}>
            <NavIcon name="stream" />
            Akış laboratuvarı
          </a>
          <a href="#/compare" aria-current={routePath === '/compare' ? 'page' : undefined}>
            <NavIcon name="compare" />
            Koşum karşılaştırması
          </a>
          <p className="sidebar-caption nav-group" id="nav-technical">
            TEKNİK
          </p>
          <a
            href="#/agents"
            aria-current={route === '/agents' ? 'page' : undefined}
            aria-describedby="nav-technical"
          >
            <NavIcon name="agents" />
            Ajan kataloğu
          </a>
        </nav>
        <div className="sidebar-bottom">
          <span className="mode-label">SİMÜLASYON ORTAMI</span>
          <p>
            Yerel ve çevrimdışı.
            <br />
            Sentetik veri ile çalışıyor.
          </p>
          <small>
            Uygulama {session.health.application_version}
            <br />
            Analiz motoru {session.health.engine_version}
          </small>
        </div>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <span className="environment">
            <span className="dot" />
            Yerel çalışma alanı
          </span>
          <div className="actions">
            <span className="role-label">
              {session.principal.role === 'writer' ? 'Okuma + yazma' : 'Salt okunur'}
            </span>
            <button className="secondary" onClick={logout}>
              Oturumu kapat
            </button>
          </div>
        </header>
        <main id="main" tabIndex={-1}>
          {page}
        </main>
        <footer>CanovaTwin X · Karar destek pilotu · Sonuçlar insan incelemesi içindir.</footer>
      </div>
    </div>
  );
}

export function Login({
  onConnect,
  onUnauthorized,
  expired,
  initialKey,
}: {
  onConnect: (session: Session) => void;
  onUnauthorized: () => void;
  expired: boolean;
  initialKey?: string;
}) {
  const [token, setToken] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const attempt = useRef<ApiClient | undefined>(undefined);
  useEffect(() => {
    if (initialKey) void open(initialKey);
    return () => {
      attempt.current?.close();
    };
  }, []);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    await open(token.trim());
  }
  async function open(key: string) {
    setError(undefined);
    setBusy(true);
    const api = new ApiClient(key, onUnauthorized);
    attempt.current = api;
    try {
      const [principal, health] = await Promise.all([api.session(), api.health()]);
      if (attempt.current !== api) return;
      attempt.current = undefined;
      setToken('');
      onConnect({ api, principal, health });
    } catch (issue) {
      if (attempt.current === api) {
        api.close();
        attempt.current = undefined;
        setError(issue);
        setBusy(false);
      }
    }
  }
  return (
    <div className="login-page">
      <div className="login-story">
        <p className="eyebrow">CANOVATWIN X / YEREL PİLOT</p>
        <h1>
          Ölçümden
          <br />
          <span>kanıta.</span>
        </h1>
        <p>
          Veri merkezi soğutmasını inceleyin.
          <br />
          Aday nedenleri, kaynakları ve ajanların izini tek yerde görün.
        </p>
        <div className="login-facts">
          <span>12 çalışan uzman</span>
          <span>Kanıtı doğrulanan rapor</span>
          <span>0 LLM çağrısı</span>
        </div>
        <small>Sentetik telemetri · Fiziksel kontrol komutu yok</small>
      </div>
      <section className="login-card" aria-labelledby="login-title">
        <span className="brand-mark" aria-hidden="true">
          CX
        </span>
        <p className="eyebrow">İNCELEME PANELİ</p>
        <h2 id="login-title">Çalışma alanına bağlanın</h2>
        <p className="muted">Yerel yapılandırmanızdaki okuma veya yazma anahtarını kullanın.</p>
        {expired && (
          <p className="notice warn" role="status">
            Oturum sona erdi. Yeniden bağlantı kurun.
          </p>
        )}
        {error !== undefined && <ErrorNotice error={error} />}
        <form onSubmit={submit}>
          <label htmlFor="access-key">Erişim anahtarı</label>
          <input
            id="access-key"
            type="password"
            autoComplete="current-password"
            value={token}
            onChange={(event) => setToken(event.target.value)}
            required
            minLength={32}
            maxLength={256}
            disabled={busy}
            aria-describedby="key-help"
          />
          <p id="key-help" className="hint">
            Anahtar bu sekmenin belleğinde kalır. Sayfayı yenilemek veya oturumu kapatmak erişimi
            temizler.
          </p>
          <button className="primary wide" disabled={busy || !token.trim()}>
            {busy ? 'Bağlantı kuruluyor…' : 'Çalışma alanını aç'}
          </button>
        </form>
        <details className="help">
          <summary>Anahtar nerede?</summary>
          <p>
            Hızlı demo için terminalde <code>canovatwin-api demo</code> komutunu çalıştırın; panel
            örnek analizlerle ve giriş yapılmış olarak açılır.
          </p>
          <p>
            Proje klasöründeki <code>.local/api-config.json</code> dosyasında{' '}
            <code>read_token</code> veya <code>write_token</code> alanını kullanın. İlk kurulum için
            kullanım rehberindeki API başlatma adımlarını izleyin. Anahtarı sohbet mesajına
            yapıştırmayın.
          </p>
        </details>
      </section>
    </div>
  );
}
