import React, { useEffect, useState } from 'react'
import { get } from '../api.js'
import PriceChart from '../components/PriceChart.jsx'
import BarChart from '../components/BarChart.jsx'

const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('en-US'))

export default function MarketAnalysisPage() {
  const [areas, setAreas] = useState([])
  const [area, setArea] = useState('Dubai Marina')
  const [propType, setPropType] = useState('apartment')
  const [analysis, setAnalysis] = useState(null)
  const [heatmap, setHeatmap] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    get('/market/areas').then((d) => setAreas(d.areas)).catch(() => {})
    get('/market/heatmap').then(setHeatmap).catch(() => {})
    runAnalysis('Dubai Marina', 'apartment')
  }, [])

  async function runAnalysis(a = area, p = propType) {
    setLoading(true)
    setError('')
    try {
      const data = await get('/market/analysis', { area: a, property_type: p })
      setAnalysis(data)
    } catch (e) {
      setError(e.message)
      setAnalysis(null)
    } finally {
      setLoading(false)
    }
  }

  const f = analysis?.forecast || {}
  const changeCls = f.direction === 'up' ? 'stat-up' : 'stat-down'
  const arrow = f.direction === 'up' ? '▲' : '▼'

  return (
    <div>
      <div className="controls">
        <label>
          Area
          <select value={area} onChange={(e) => setArea(e.target.value)}>
            {areas.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
        </label>
        <label>
          Property type
          <select value={propType} onChange={(e) => setPropType(e.target.value)}>
            <option value="apartment">Apartment</option>
            <option value="villa">Villa</option>
          </select>
        </label>
        <button disabled={loading} onClick={() => runAnalysis()}>
          {loading ? 'Loading…' : 'Analyze market'}
        </button>
        {error && <span className="muted" style={{ color: 'var(--red)' }}>{error}</span>}
      </div>

      {analysis && (
        <>
          <div className="grid">
            <div className="card">
              <h3>Median price</h3>
              <div className="value">AED {fmt(analysis.median_price)}</div>
              <div className="sub">{analysis.area} · {analysis.property_type}s</div>
            </div>
            <div className="card">
              <h3>Price range</h3>
              <div className="value">{fmt(analysis.min_price)} – {fmt(analysis.max_price)}</div>
              <div className="sub">AED per month</div>
            </div>
            <div className="card">
              <h3>Transactions</h3>
              <div className="value">{analysis.deal_count}</div>
              <div className="sub">last 12 months</div>
            </div>
            <div className="card">
              <h3>Next-month forecast</h3>
              <div className="value">{fmt(f.next_month_price)}</div>
              <div className={`sub ${changeCls}`}>{arrow} {Math.abs(f.change_percent || 0)}%</div>
            </div>
          </div>

          <h3 className="section-title">Price dynamics (12 months)</h3>
          <div className="card chart-wrap">
            <PriceChart data={analysis.chart} />
          </div>

          <div className="flex">
            <div className="card grow">
              <h3>Forecast vs current</h3>
              <BarChart data={analysis.forecast_chart} />
            </div>
            <div className="card grow">
              <h3>Recent deals</h3>
              <table>
                <thead>
                  <tr><th>Date</th><th>Type</th><th>BR</th><th>Sqft</th><th>AED/mo</th></tr>
                </thead>
                <tbody>
                  {(analysis.deals || []).map((d) => (
                    <tr key={d.id}>
                      <td>{d.date}</td>
                      <td>{d.type}</td>
                      <td>{d.bedrooms}</td>
                      <td>{d.sqft}</td>
                      <td>{fmt(d.price)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <h3 className="section-title">Price map — Dubai districts (median 2BR rent)</h3>
      {heatmap && (
        <div className="heat-list">
          {heatmap.areas.map((a) => (
            <div key={a.area} className="heat-item" style={{ background: a.color }}>
              <span>{a.area}</span>
              <span className="price">AED {fmt(a.median_price)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
