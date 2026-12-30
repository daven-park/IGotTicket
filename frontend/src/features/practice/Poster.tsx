import type { Concert } from './concertExamples';

function Artwork({ id }: { id: Concert['id'] }) {
  if (id === 'nol') return (
    <>
      <rect width="300" height="400" fill="#101114" />
      <circle cx="118" cy="256" r="104" fill="#d9dbe0" />
      <circle cx="138" cy="236" r="104" fill="#101114" />
      {Array.from('GRAVITY', (letter, index) => (
        <text key={index} x={26 + index * 36} y={92 + index * index * 6.4} fontSize="44" fontWeight="900" fill="#fff">{letter}</text>
      ))}
      <text x="26" y="40" fontSize="15" fontWeight="700" fill="#fff">XIA</text>
    </>
  );
  if (id === 'melon') return (
    <>
      <rect width="300" height="400" fill="#c9f25d" />
      <path d="M150 62 184 158 286 160 205 222 234 320 150 262 66 320 95 222 14 160 116 158Z" fill="#fff" />
      <text x="150" y="196" fontSize="25" fontWeight="900" textAnchor="middle" fill="#15402c">INTO THE</text>
      <text x="150" y="232" fontSize="38" fontWeight="900" textAnchor="middle" fill="#15402c">WISH</text>
      <text x="150" y="40" fontSize="17" fontWeight="800" textAnchor="middle" fill="#15402c">NCT WISH</text>
    </>
  );
  if (id === 'yes24') return (
    <>
      <rect width="300" height="400" fill="#f6e7c8" />
      {[0, 2, 4].map((column) => <path key={column} d={`M${column * 60} 0h60v104a30 30 0 0 1-60 0Z`} fill="#d8421c" />)}
      <text x="20" y="232" fontSize="74" fontWeight="900" fill="#23201c">D&amp;E</text>
      <text x="22" y="272" fontSize="32" fontWeight="900" fill="#d8421c">STIVAL</text>
      <text x="22" y="302" fontSize="13" fontWeight="700" fill="#23201c">SUPER JUNIOR-D&amp;E</text>
    </>
  );
  return (
    <>
      <rect width="300" height="400" fill="#1d3f8f" />
      <path d="M150 128 330 400H-30Z" fill="#14181f" />
      <path d="M147 168h6l6 52h-18ZM138 250h24l10 70h-44Z" fill="#f4d34a" />
      <text x="22" y="62" fontSize="28" fontWeight="900" fill="#fff">KEEP DREAMIN’</text>
      <text x="22" y="96" fontSize="28" fontWeight="900" fill="#f4d34a">KEEP RUNNIN’</text>
      <text x="22" y="122" fontSize="13" fontWeight="700" fill="#fff">CNBLUE</text>
    </>
  );
}

export default function Poster({ concert }: { concert: Concert }) {
  const dark = concert.id === 'nol' || concert.id === 'link';
  return (
    <svg viewBox="0 0 300 400" role="img" aria-label={`${concert.title} 포스터`} className="store-poster">
      <Artwork id={concert.id} />
      <text x="22" y="380" fontSize="12" fontWeight="600" fill={dark ? '#fff' : '#23201c'}>
        {concert.dates[0].slice(0, 10)} – {concert.dates[concert.dates.length - 1].slice(5, 10)}
      </text>
    </svg>
  );
}
