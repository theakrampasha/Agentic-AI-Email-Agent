import React from 'react';

export function NeonRobotIllustration({ active = false }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className="w-11 h-11 shrink-0 drop-shadow-[0_0_12px_rgba(217,70,239,0.45)]"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="robotGrad" x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF7A18" />
          <stop offset="50%" stopColor="#FF287C" />
          <stop offset="100%" stopColor="#9333EA" />
        </linearGradient>
      </defs>
      <line x1="32" y1="6" x2="32" y2="14" stroke="url(#robotGrad)" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="5" r="3" fill={active ? '#00E89D' : '#FFB020'} />
      <rect x="14" y="14" width="36" height="28" rx="10" fill="#1B1524" stroke="url(#robotGrad)" strokeWidth="2.2" />
      <rect x="20" y="22" width="24" height="11" rx="5.5" fill="#100D16" stroke="rgba(255,255,255,0.12)" strokeWidth="1" />
      <circle cx="26.5" cy="27.5" r="2.6" fill="#00E89D" />
      <circle cx="37.5" cy="27.5" r="2.6" fill="#FF7A18" />
      <path d="M22 46C22 43.7909 23.7909 42 26 42H38C40.2091 42 42 43.7909 42 46V54C42 56.2091 40.2091 58 38 58H26C23.7909 58 22 56.2091 22 54V46Z" fill="#1B1524" stroke="url(#robotGrad)" strokeWidth="2" />
      <rect x="28" y="47" width="8" height="4" rx="2" fill="url(#robotGrad)" />
    </svg>
  );
}

export function NeonEnvelopeIllustration() {
  return (
    <svg
      viewBox="0 0 220 120"
      className="w-48 h-28 shrink-0 hidden md:block drop-shadow-[0_0_24px_rgba(255,40,124,0.35)]"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="envStroke" x1="20" y1="15" x2="200" y2="105" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FF7A18" />
          <stop offset="50%" stopColor="#FF287C" />
          <stop offset="100%" stopColor="#9333EA" />
        </linearGradient>
        <linearGradient id="envFill" x1="40" y1="20" x2="180" y2="100" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="rgba(255,122,24,0.20)" />
          <stop offset="50%" stopColor="rgba(255,40,124,0.16)" />
          <stop offset="100%" stopColor="rgba(147,51,234,0.22)" />
        </linearGradient>
      </defs>
      {/* Flowing neon light trails */}
      <path d="M8 82C45 64 78 96 122 86C166 76 190 50 214 58" stroke="url(#envStroke)" strokeOpacity="0.45" strokeWidth="2" strokeLinecap="round" />
      <path d="M16 42C54 24 92 48 136 32C174 18 196 28 212 38" stroke="#D946EF" strokeOpacity="0.35" strokeWidth="1.5" strokeLinecap="round" />
      {/* 3D tilted glass envelope */}
      <g transform="rotate(-6 110 60)">
        <rect x="46" y="24" width="128" height="76" rx="14" fill="url(#envFill)" stroke="url(#envStroke)" strokeWidth="2.2" />
        <path d="M50 31L110 68L170 31" stroke="url(#envStroke)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M52 93L90 61" stroke="rgba(255,255,255,0.22)" strokeWidth="1.6" strokeLinecap="round" />
        <path d="M168 93L130 61" stroke="rgba(255,255,255,0.22)" strokeWidth="1.6" strokeLinecap="round" />
      </g>
      <circle cx="184" cy="24" r="4" fill="#FF7A18" />
      <circle cx="34" cy="84" r="3" fill="#00E89D" />
      <circle cx="194" cy="86" r="2.5" fill="#D946EF" />
    </svg>
  );
}
