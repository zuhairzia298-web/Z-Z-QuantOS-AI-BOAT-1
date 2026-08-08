import { Routes, Route, Link, useLocation } from 'react-router-dom';
import Dashboard from './pages/Dashboard.jsx';
import MarketData from './pages/MarketData.jsx';
import News from './pages/News.jsx';
import Economic from './pages/Economic.jsx';
import Macro from './pages/Macro.jsx';
import Technical from './pages/Technical.jsx';
import SmartMoney from './pages/SmartMoney.jsx';
import AIDecision from './pages/AIDecision.jsx';
import Agents from './pages/Agents.jsx';
import TradingControl from './pages/TradingControl.jsx';
import Trading from './pages/Trading.jsx';
import Portfolio from './pages/Portfolio.jsx';
import Backtest from './pages/Backtest.jsx';
import Historical from './pages/Historical.jsx';
import Alerts from './pages/Alerts.jsx';
import Reports from './pages/Reports.jsx';
import Research from './pages/Research.jsx';
import SystemAdmin from './pages/SystemAdmin.jsx';
import CloudInfrastructure from './pages/CloudInfrastructure.jsx';
import DevOps from './pages/DevOps.jsx';
import ProductionReadiness from './pages/ProductionReadiness.jsx';
import SystemValidation from './pages/SystemValidation.jsx';
import Connections from './pages/Connections.jsx';

const NAV = [
  { section: 'Command Center', items: [
    { path: '/trading-control', label: 'Trading Control', icon: '◈', batch: 'B13' },
    { path: '/', label: 'Live Dashboard', icon: '◈', batch: 'B01-02' }
  ]},
  { section: 'Intelligence', items: [
    { path: '/news', label: 'News Terminal', icon: '▣', batch: 'B03' },
    { path: '/economic', label: 'Economic Calendar', icon: '▤', batch: 'B05' },
    { path: '/macro', label: 'Macro Intelligence', icon: '◉', batch: 'B11' },
    { path: '/historical', label: 'Historical Intel', icon: '▦', batch: 'B06' }
  ]},
  { section: 'Markets', items: [
    { path: '/market', label: 'Market Data Engine', icon: '◈', batch: 'B04' },
    { path: '/technical', label: 'Technical Analysis', icon: '◮', batch: 'B08' },
    { path: '/smc', label: 'Smart Money', icon: '◭', batch: 'B09' }
  ]},
  { section: 'AI', items: [
    { path: '/ai', label: 'AI Decision Center', icon: '✦', batch: 'B07' },
    { path: '/agents', label: 'AI Agents', icon: '✧', batch: 'B07' }
  ]},
  { section: 'Execution', items: [
    { path: '/trading', label: 'Trading Engine + MT5', icon: '⇄', batch: 'B12-22' },
    { path: '/portfolio', label: 'Portfolio', icon: '▨', batch: 'B17-18' },
    { path: '/backtest', label: 'Backtesting Lab', icon: '▤', batch: 'B20' }
  ]},
  { section: 'Operations', items: [
    { path: '/alerts', label: 'Alerts & Notifications', icon: '❒', batch: 'B24' },
    { path: '/reports', label: 'Reports', icon: '▧', batch: 'B25' },
    { path: '/research', label: 'Research Lab', icon: '⬢', batch: 'B26-28' },
    { path: '/system', label: 'Admin & Infrastructure', icon: '⚙', batch: 'B29-37' }
  ]},
  { section: 'Enterprise', items: [
    { path: '/cloud', label: 'Cloud Infrastructure', icon: '☁', batch: 'B38' },
    { path: '/devops', label: 'DevOps & CI/CD', icon: '⇶', batch: 'B39' },
    { path: '/production', label: 'Production Readiness', icon: '▲', batch: 'B40' },
    { path: '/validation', label: 'System Validation', icon: '✓', batch: 'B41' }
  ]},
  { section: 'Integrations', items: [
    { path: '/connections', label: 'Connections', icon: '⇌', batch: 'B42' }
  ]}
];

function Sidebar({ onNavigate }) {
  const { pathname } = useLocation();
  return (
    <aside className="sidebar">
      <div className="logo">
        <div className="logo-mark">ZQ</div>
        <div className="logo-text">
          <h1>ZZ_QuantOS</h1>
          <span>AI BOAT · Operating System</span>
        </div>
      </div>
      <nav>
        {NAV.map((section) => (
          <div key={section.section} className="nav-section">
            <div className="nav-heading">{section.section}</div>
            {section.items.map((item) => (
              <Link
                key={item.path}
                to={item.path}
                onClick={onNavigate}
                className={`nav-item ${pathname === item.path ? 'active' : ''}`}
              >
                <span className="nav-icon">{item.icon}</span>
                <span className="nav-label">{item.label}</span>
                <span className="nav-batch">{item.batch}</span>
              </Link>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-footer">
        <div className="status-dot" /> System Online
        <span className="ver">v1.0.0</span>
      </div>
    </aside>
  );
}

function Header({ title }) {
  return (
    <header className="topbar">
      <div className="topbar-title">{title}</div>
      <div className="topbar-meta">
        <span className="pill" id="clock" />
        <span className="pill">Port 3001 · Live</span>
        <span className="pill accent">AI Engine Active</span>
      </div>
    </header>
  );
}

export default function App() {
  const { pathname } = useLocation();
  const titles = {
    '/': 'Live Dashboard · Enterprise Command Center',
    '/trading-control': 'Trading Control · Mode & Risk Override',
    '/news': 'News Intelligence Terminal',
    '/economic': 'Economic Calendar Intelligence',
    '/macro': 'Macro Intelligence',
    '/historical': 'Historical Intelligence',
    '/market': 'Market Data Engine',
    '/technical': 'Enterprise Technical Analysis Engine',
    '/smc': 'Smart Money Concepts',
    '/ai': 'AI Decision Center · Multi-Agent Consensus',
    '/agents': 'AI Agents Management · Core & Custom Consensus',
    '/trading': 'Trading Engine & MT5 Integration',
    '/portfolio': 'Portfolio Management',
    '/backtest': 'Backtesting & Strategy Validation',
    '/alerts': 'Alerts & Notifications Center',
    '/reports': 'Report Generation Studio',
    '/research': 'Research Laboratory & Data Pipelines',
    '/system': 'Admin · Security · Infrastructure',
    '/cloud': 'Cloud Infrastructure Management',
    '/devops': 'DevOps & CI/CD Pipeline Center',
    '/production': 'Production Readiness & Go-Live',
    '/validation': 'Enterprise System Validation & Certification',
    '/connections': 'Connections & Integrations'
  };
  return (
    <div className="app">
      <Sidebar />
      <div className="main">
        <Header title={titles[pathname] || 'ZZ_QuantOS AI BOAT'} />
        <div className="content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/news" element={<News />} />
            <Route path="/economic" element={<Economic />} />
            <Route path="/macro" element={<Macro />} />
            <Route path="/historical" element={<Historical />} />
            <Route path="/market" element={<MarketData />} />
            <Route path="/technical" element={<Technical />} />
            <Route path="/smc" element={<SmartMoney />} />
            <Route path="/ai" element={<AIDecision />} />
            <Route path="/agents" element={<Agents />} />
            <Route path="/trading-control" element={<TradingControl />} />
            <Route path="/trading" element={<Trading />} />
            <Route path="/portfolio" element={<Portfolio />} />
            <Route path="/backtest" element={<Backtest />} />
            <Route path="/alerts" element={<Alerts />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/research" element={<Research />} />
            <Route path="/system" element={<SystemAdmin />} />
            <Route path="/cloud" element={<CloudInfrastructure />} />
            <Route path="/devops" element={<DevOps />} />
            <Route path="/production" element={<ProductionReadiness />} />
            <Route path="/validation" element={<SystemValidation />} />
            <Route path="/connections" element={<Connections />} />
          </Routes>
        </div>
      </div>
    </div>
  );
}
