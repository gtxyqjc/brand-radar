import { SlidersHorizontal } from 'lucide-react'
import { Button } from './components/button'
import { defaults, industries, newsTypes, type Preferences } from './recommendations'

export function RecommendationSettings({ value, onChange }: { value: Preferences; onChange: (next: Preferences) => void }) {
  return <details className="recommendation-settings">
    <summary><SlidersHorizontal size={16} /> 推荐设置</summary>
    <div className="recommendation-grid">
      <fieldset><legend>行业推荐权重</legend>
        {industries.map(item => <label className="weight-row" key={item.id}>
          <span>{item.label}</span><input type="range" min="0" max="100" step="5" value={value.weights[item.id]}
            onChange={event => onChange({ ...value, weights: { ...value.weights, [item.id]: Number(event.target.value) } })} />
          <output>{value.weights[item.id]}</output>
        </label>)}
      </fieldset>
      <fieldset className="type-options"><legend>默认展示的资讯类型</legend>
        {newsTypes.map(item => <label key={item.id}><input type="checkbox" checked={value.enabled.includes(item.id)} onChange={event => onChange({
          ...value, enabled: event.target.checked ? [...value.enabled, item.id] : value.enabled.filter(id => id !== item.id),
        })} /> {item.label}</label>)}
      </fieldset>
    </div>
    <div className="recommendation-actions"><span>偏好保存在此浏览器。</span><Button variant="outline" onClick={() => onChange(defaults)}>恢复默认</Button></div>
  </details>
}
