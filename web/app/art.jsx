// Small original, scalable illustrations for prompt cards and empty states.
export function Genie({ size = 95 }) {
  return (
    <svg
      width={size * 1.28}
      height={size}
      viewBox="0 0 144 112"
      aria-hidden="true"
    >
      <g fill="#ff592e">
        <path d="M18 70C6 58 4 75 0 76c8 1 9 15 18 4Z" />
        <path d="M126 70c12-12 14 5 18 6-8 1-9 15-18 4Z" />
        <path d="M21 75c0-27 15-46 39-52C78 19 74 5 88 3c-6 11-3 17 8 22 17 9 28 26 28 47 0 26-20 33-53 33-32 0-50-5-50-30Z" />
      </g>
      <path
        d="M34 57c3-10 10-17 17-20"
        stroke="#ff9872"
        strokeWidth="5"
        strokeLinecap="round"
        fill="none"
      />
      <g fill="#291c19">
        <ellipse cx="54" cy="68" rx="4.5" ry="7.5" />
        <ellipse cx="90" cy="68" rx="4.5" ry="7.5" />
      </g>
      <path
        d="M65 75q7 10 14 0"
        fill="none"
        stroke="#291c19"
        strokeLinecap="round"
        strokeWidth="3.5"
      />
      <g fill="#ffac89">
        <ellipse cx="43" cy="79" rx="7" ry="4" />
        <ellipse cx="101" cy="79" rx="7" ry="4" />
      </g>
      <path
        d="M21 15Q21 28 8 29q13 0 13 14 1-14 14-14-13-1-14-14M122 5q0 11-10 11 10 1 10 11 1-10 11-11-10 0-11-11"
        fill="#f6ac20"
      />
    </svg>
  );
}

export function Art({ type }) {
  return (
    <svg
      aria-hidden="true"
      width="58"
      height="58"
      viewBox="0 0 72 72"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      {type === 0 ? (
        <g transform="rotate(10 36 36)">
          <path
            d="M9 55C43 49 26 18 47 18c25 1 13 44-35 42Q5 60 9 55"
            fill="#ef4129"
          />
          <path d="M39 30q2-6 7-6M34 41l2-3" stroke="#ffa380" strokeWidth="4" />
          <path d="M36 23q11-17 25-1l-7 1 1 6-10-8Z" fill="#387844" />
          <path
            d="M50 19q0-10 8-12"
            stroke="#387844"
            fill="none"
            strokeWidth="5"
          />
          <path
            d="m16 25 3 5m8-13-1 7M9 37l7 1"
            stroke="#ff9221"
            strokeWidth="3"
          />
        </g>
      ) : type === 1 ? (
        <g>
          <circle cx="36" cy="40" r="24" fill="#f4aa27" />
          <circle cx="36" cy="40" r="18.5" fill="#fff8df" />
          <path d="M36 22v18l15-10a18 18 0 0 0-15-8" fill="#ffd578" />
          <path
            d="M36 40V27m0 13 10 5M31 9h10m-5 1v4m17 7 4-5"
            fill="none"
            stroke="#74432a"
            strokeWidth="4"
          />
          <path d="M5 28h10M2 37h9M6 46h7" stroke="#f4aa27" strokeWidth="3" />
        </g>
      ) : type === 2 ? (
        <g>
          <path d="M34 48Q23 11 61 10q3 42-27 38" fill="#4c955f" />
          <path d="M32 51Q6 50 9 23q23 2 23 28" fill="#95bb52" />
          <path
            d="M28 61q5-18 24-40M30 53 17 34"
            stroke="#275f4a"
            strokeWidth="3.5"
            fill="none"
          />
          <path d="m19 7 2 6 6 2-6 2-2 6-2-6-6-2 6-2Z" fill="#ebb137" />
        </g>
      ) : (
        <g>
          <ellipse cx="36" cy="46" rx="29" ry="12" fill="#a14736" />
          {[
            [25, 37],
            [47, 36],
            [36, 24],
            [36, 43],
          ].map(([x, y]) => (
            <g key={y}>
              <circle cx={x} cy={y} r="13" fill="#a84a24" />
              <circle cx={x - 2} cy={y - 2} r="11" fill="#d36a28" />
              <ellipse cx={x - 5} cy={y - 6} rx="4" ry="2" fill="#ffb064" />
            </g>
          ))}
          <path d="M7 44Q36 61 65 44 60 66 36 66T7 44" fill="#e77381" />
          <path
            d="M19 51q14 5 32 1"
            stroke="#ffc2ba"
            strokeWidth="3"
            fill="none"
          />
          <path
            d="m29 14 6 4m4-1 3-6m-4 28 4-3"
            stroke="#74923d"
            strokeWidth="3"
          />
        </g>
      )}
    </svg>
  );
}

export function Bag() {
  return (
    <svg width="144" height="132" viewBox="0 0 160 146" aria-hidden="true">
      <ellipse cx="80" cy="129" rx="55" ry="6" fill="#efe7dd" />
      <g transform="rotate(-7 80 75)">
        <path d="M40 47h74l10 78H32Z" fill="#f9d5a5" />
        <path d="M114 47 99 59l3 65 22 1Z" fill="#e7b782" />
        <path d="M40 47h74l-15 12H33Z" fill="#d6a46c" />
        <path d="M33 59h66l3 66H28Z" fill="#ffe0b9" />
        <path
          d="M51 64V46a15 19 0 1 1 30 0v18"
          stroke="#9f673c"
          strokeWidth="4"
          fill="none"
        />
        <g fill="#a26b3b">
          <circle cx="51" cy="89" r="3" />
          <circle cx="79" cy="89" r="3" />
        </g>
        <path
          d="M60 94q5 7 10 0"
          stroke="#a26b3b"
          strokeWidth="3"
          fill="none"
        />
      </g>
      <path
        d="m24 34-6-9m16 4-2-11M14 44l-9-3"
        stroke="#f8ab5a"
        strokeWidth="3"
      />
      <path d="m132 48 4 10 10 4-10 4-4 10-4-10-10-4 10-4Z" fill="#ffab45" />
    </svg>
  );
}
