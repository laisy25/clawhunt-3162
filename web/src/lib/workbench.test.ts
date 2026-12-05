import { describe, expect, it } from 'vitest';
import { filterMembers, formatRenewal, summarizeKpis, type Member } from './workbench';

const MEMBERS: Member[] = [
  { id: 'm1', name: '青禾智造', tier: 'gold', spaceId: 'A-101', seats: 12, renewalDueDays: 12 },
  { id: 'm2', name: '云帆物流', tier: 'silver', spaceId: 'A-204', seats: 6, renewalDueDays: 45 },
  { id: 'm3', name: '樾山设计', tier: 'bronze', spaceId: 'B-308', seats: 3, renewalDueDays: -2 },
];

describe('filterMembers', () => {
  it('空关键词返回全量，且不修改入参', () => {
    expect(filterMembers(MEMBERS, '   ')).toHaveLength(3);
    expect(MEMBERS).toHaveLength(3);
  });

  it('按企业名与空间编号都能命中', () => {
    expect(filterMembers(MEMBERS, '青禾').map((m) => m.id)).toEqual(['m1']);
    expect(filterMembers(MEMBERS, 'b-308').map((m) => m.id)).toEqual(['m3']);
  });
});

describe('summarizeKpis', () => {
  it('统计会员数、工位、30 天内到期数与等级加权分', () => {
    expect(summarizeKpis(MEMBERS)).toEqual({
      total: 3,
      seats: 21,
      renewalSoon: 2,
      tierScore: 6,
    });
  });

  it('空列表返回全零，避免页面出现 NaN', () => {
    expect(summarizeKpis([])).toEqual({ total: 0, seats: 0, renewalSoon: 0, tierScore: 0 });
  });
});

describe('formatRenewal', () => {
  it('逾期、当天、临期三种文案', () => {
    expect(formatRenewal(-1)).toBe('已逾期');
    expect(formatRenewal(0)).toBe('今天到期');
    expect(formatRenewal(7)).toBe('7 天后到期');
  });
});
