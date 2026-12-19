export function sections(venue: string) {
  const stands = venue === 'KSPO DOME' ? ['1층', '2층']
    : venue === '고척스카이돔' ? ['1층', '2층', '3층', '4층'] : ['100', '200', '300'];
  return ['A', 'VIP', 'B', ...stands];
}

export const seatIds = Array.from({ length: 24 }, (_, i) => i + 1);
const inventory = seatIds.filter(id => (Math.ceil(id / 6) + (id - 1) % 6 + 1) % 3 !== 0);
export function available(zone: string, rank: number, seconds: number) {
  const premium = zone === 'VIP';
  const taken = Math.floor(rank / (premium ? 800 : 1400)) + Math.floor(Math.max(0, seconds) / (premium ? 4 : 6));
  return inventory.slice(Math.min(taken, inventory.length - 1));
}

export function seatName(zone: string, id: number) {
  return zone + ' 구역 ' + Math.ceil(id / 6) + '행 ' + ((id - 1) % 6 + 1) + '번';
}
