import { useState } from 'react';
import { Button, Card, Tag } from 'tdesign-react';
import { filterMembers, formatRenewal, summarizeKpis, type Member } from './lib/workbench';

const MEMBERS: Member[] = [
  { id: 'm1', name: '青禾智造', tier: 'gold', spaceId: 'A-101', seats: 12, renewalDueDays: 12 },
  { id: 'm2', name: '云帆物流', tier: 'silver', spaceId: 'A-204', seats: 6, renewalDueDays: 45 },
  { id: 'm3', name: '樾山设计', tier: 'bronze', spaceId: 'B-308', seats: 3, renewalDueDays: -2 },
  { id: 'm4', name: '知野生物', tier: 'gold', spaceId: 'C-402', seats: 8, renewalDueDays: 28 },
];

const TIER_LABEL = { gold: '金卡', silver: '银卡', bronze: '普通' } as const;

export default function App() {
  const [keyword, setKeyword] = useState('');
  const rows = filterMembers(MEMBERS, keyword);
  const kpis = summarizeKpis(MEMBERS);

  return (
    <main className="workbench">
      <header className="workbench__header">
        <h1>会员空间 · 运营工作台</h1>
        <p>示例页面：仅用于验证前端 CI（Lint / Typecheck / Test / Build / 体积门禁）。</p>
      </header>

      <section className="workbench__kpis">
        <Card title="会员总数" bordered>
          <strong>{kpis.total}</strong>
        </Card>
        <Card title="在租工位" bordered>
          <strong>{kpis.seats}</strong>
        </Card>
        <Card title="30 天内到期" bordered>
          <strong>{kpis.renewalSoon}</strong>
        </Card>
        <Card title="等级加权分" bordered>
          <strong>{kpis.tierScore}</strong>
        </Card>
      </section>

      <section className="workbench__toolbar">
        <input
          aria-label="搜索会员"
          value={keyword}
          placeholder="按企业名或空间编号搜索"
          onChange={(e) => setKeyword(e.target.value)}
        />
        <Button theme="primary" variant="outline" onClick={() => setKeyword('')}>
          清空
        </Button>
      </section>

      <table className="workbench__table">
        <thead>
          <tr>
            <th>企业</th>
            <th>等级</th>
            <th>空间</th>
            <th>工位</th>
            <th>续费</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.id}>
              <td>{m.name}</td>
              <td>
                <Tag theme={m.tier === 'gold' ? 'warning' : 'default'}>{TIER_LABEL[m.tier]}</Tag>
              </td>
              <td>{m.spaceId}</td>
              <td>{m.seats}</td>
              <td>{formatRenewal(m.renewalDueDays)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {rows.length === 0 ? <p className="workbench__empty">没有匹配的会员企业。</p> : null}
    </main>
  );
}
