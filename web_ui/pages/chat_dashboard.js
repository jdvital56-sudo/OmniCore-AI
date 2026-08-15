import React, { useEffect, useRef, useState } from 'react'
import { get, post } from '../api.js'

const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('en-US'))

export default function ChatDashboardPage() {
  const [session, setSession] = useState('demo')
  const [input, setInput] = useState('')
  const [messages, setMessages] = useState([
    { role: 'bot', text: 'Hi! I am OmniCore-AI. Send a message to start a dialog, or try "8000" → "2" → "Marina" → "ASAP".' },
  ])
  const [lastReply, setLastReply] = useState(null)
  const [leads, setLeads] = useState([])
  const [notifications, setNotifications] = useState([])
  const boxRef = useRef(null)

  async function refresh() {
    get('/leads').then((d) => setLeads(d.leads)).catch(() => {})
    get('/notifications').then((d) => setNotifications(d.notifications)).catch(() => {})
  }

  useEffect(() => {
    refresh()
    const t = setInterval(refresh, 8000)
    return () => clearInterval(t)
  }, [])

  useEffect(() => {
    boxRef.current?.scrollTo({ top: boxRef.current.scrollHeight })
  }, [messages])

  async function send(text) {
    if (!text.trim()) return
    setMessages((m) => [...m, { role: 'user', text }])
    setInput('')
    try {
      const reply = await post('/chat/test', { session_id: session, channel: 'web', text })
      setMessages((m) => [...m, { role: 'bot', text: reply.text }])
      setLastReply(reply)
      refresh()
    } catch (e) {
      setMessages((m) => [...m, { role: 'bot', text: `Error: ${e.message}` }])
    }
  }

  function simulateFullDialog() {
    const sid = `demo-${Date.now()}`
    setSession(sid)
    ;['Hello', '8000', '2', 'Marina', 'ASAP'].reduce((p, m) => p.then(() => new Promise((r) => {
      setMessages((ms) => [...ms, { role: 'user', text: m }])
      post('/chat/test', { session_id: sid, channel: 'web', text: m }).then((reply) => {
        setMessages((ms) => [...ms, { role: 'bot', text: reply.text }])
        setLastReply(reply)
        refresh()
        setTimeout(r, 350)
      })
    })), Promise.resolve())
  }

  const badge = (t) => <span className={`badge ${t || 'cold'}`}>{(t || 'cold').toUpperCase()}</span>

  return (
    <div>
      <div className="controls">
        <label>
          Session ID
          <input value={session} onChange={(e) => setSession(e.target.value)} />
        </label>
        <button onClick={simulateFullDialog}>▶ Simulate full dialog</button>
        <button onClick={refresh}>Refresh data</button>
      </div>

      <div className="flex">
        <div className="grow">
          <h3 className="section-title">Chat simulator</h3>
          <div className="chat-box" ref={boxRef}>
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role}`}>{m.text}</div>
            ))}
          </div>
          <div className="chat-input">
            <input
              value={input}
              placeholder="Type a message…"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && send(input)}
            />
            <button onClick={() => send(input)}>Send</button>
          </div>

          {lastReply?.listings?.length > 0 && (
            <>
              <h3 className="section-title">Suggested listings (reply)</h3>
              <div className="heat-list">
                {lastReply.listings.map((l) => (
                  <div key={l.id} className="listing-card">
                    <img src={l.image_url} alt={l.id} />
                    <div>{l.area} · {l.bedrooms}BR · {l.sqft} sqft</div>
                    <div className="price">AED {fmt(l.rent_monthly_aed)}/mo</div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>

        <div className="grow">
          <h3 className="section-title">Agent notifications — hot leads</h3>
          <div className="card" style={{ marginBottom: 18 }}>
            {notifications.length === 0 && <div className="muted">No notifications yet.</div>}
            {notifications.map((n) => (
              <div key={n.id} style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
                <div className="badge hot">HOT LEAD</div>
                <div style={{ marginTop: 6, fontSize: 13 }}>{n.message}</div>
                <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>{n.created_at}</div>
              </div>
            ))}
          </div>

          <h3 className="section-title">Leads</h3>
          <div className="card">
            <table>
              <thead>
                <tr><th>Channel</th><th>Area</th><th>BR</th><th>Budget</th><th>Move-in</th><th>Temp</th></tr>
              </thead>
              <tbody>
                {leads.length === 0 && <tr><td colSpan={6} className="muted">No leads yet. Try the simulator.</td></tr>}
                {leads.map((l) => (
                  <tr key={l.id}>
                    <td>{l.channel}</td>
                    <td>{l.area}</td>
                    <td>{l.bedrooms ?? '—'}</td>
                    <td>{l.budget ? fmt(l.budget) : '—'}</td>
                    <td>{l.move_in_date || '—'}</td>
                    <td>{badge(l.temperature)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  )
}
