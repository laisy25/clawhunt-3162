interface MemberCard {
  id: string;
  name: string;
  tier: string;
  seat: string;
  renewal: string;
}

interface PageData {
  members: MemberCard[];
  keyword: string;
  visible: MemberCard[];
}

interface PageInstance {
  data: PageData;
  setData(patch: Partial<PageData>): void;
}

const MEMBERS: MemberCard[] = [
  { id: 'm1', name: '青禾智造', tier: '金卡', seat: 'A-101', renewal: '12 天后到期' },
  { id: 'm2', name: '云帆物流', tier: '银卡', seat: 'A-204', renewal: '45 天后到期' },
  { id: 'm3', name: '樾山设计', tier: '普通', seat: 'B-308', renewal: '已逾期' },
];

function pick(list: MemberCard[], keyword: string): MemberCard[] {
  const kw = keyword.trim().toLowerCase();
  if (!kw) {
    return list;
  }
  return list.filter(
    (m) => m.name.toLowerCase().includes(kw) || m.seat.toLowerCase().includes(kw),
  );
}

Page({
  data: {
    members: MEMBERS,
    keyword: '',
    visible: MEMBERS,
  },

  onLoad(this: PageInstance) {
    this.setData({ visible: pick(this.data.members, this.data.keyword) });
  },

  onKeyword(this: PageInstance, event: WxInputEvent) {
    const keyword = event.detail.value ?? '';
    this.setData({ keyword, visible: pick(this.data.members, keyword) });
  },

  onRefresh(this: PageInstance) {
    this.setData({ visible: pick(this.data.members, this.data.keyword) });
    wx.showToast({ title: '已刷新', icon: 'none' });
  },
});
