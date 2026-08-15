import React, { useState } from 'react'
import ReactDOM from 'react-dom/client'
import MarketAnalysisPage from './pages/market_analysis.js'
import ChatDashboardPage from './pages/chat_dashboard.js'
import './styles.css'

function App() {
  const [page, setPage] = useState('market')

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="logo">◆</span>
          <div>
            <h1>OmniCore-AI</h1>
            <p>Dubai Real-Estate Intelligence</p>
          </div>
        </div>
        <nav>
          <button className={page === 'market' ? 'active' : ''} onClick={() => setPage('market')}>
            Market Analysis
          </button>
          <button className={page === 'chat' ? 'active' : ''} onClick={() => setPage('chat')}>
            Leads & Chat
          </button>
        </nav>
      </header>
      <main>
        {page === 'market' ? <MarketAnalysisPage /> : <ChatDashboardPage />}
      </main>
    </div>
  )
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />)
