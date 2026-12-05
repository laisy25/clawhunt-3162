export type MemberTier = 'gold' | 'silver' | 'bronze';

export interface Member {
  id: string;
  name: string;
  tier: MemberTier;
  spaceId: string;
  seats: number;
  renewalDueDays: number;
}

const TIER_WEIGHT: Record<MemberTier, number> = {
  gold: 3,
  silver: 2,
  bronze: 1,
};

export interface Kpis {
  total: number;
  seats: number;
  renewalSoon: number;
  tierScore: number;
}

export function filterMembers(members: Member[], keyword: string): Member[] {
  const kw = keyword.trim().toLowerCase();
  if (!kw) {
    return members;
  }
  return members.filter(
    (m) => m.name.toLowerCase().includes(kw) || m.spaceId.toLowerCase().includes(kw),
  );
}

export function summarizeKpis(members: Member[]): Kpis {
  return members.reduce<Kpis>(
    (acc, m) => ({
      total: acc.total + 1,
      seats: acc.seats + m.seats,
      renewalSoon: acc.renewalSoon + (m.renewalDueDays <= 30 ? 1 : 0),
      tierScore: acc.tierScore + TIER_WEIGHT[m.tier],
    }),
    { total: 0, seats: 0, renewalSoon: 0, tierScore: 0 },
  );
}

export function formatRenewal(days: number): string {
  if (days < 0) {
    return '已逾期';
  }
  if (days === 0) {
    return '今天到期';
  }
  return days + ' 天后到期';
}
