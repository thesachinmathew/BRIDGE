import React from 'react';

interface BridgeLogoProps {
  size?: number;
}

export const BridgeLogo: React.FC<BridgeLogoProps> = ({ size = 24 }) => (
  <svg
    width={size}
    height={size}
    viewBox="0 0 28 28"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    aria-label="BRIDGE geometric mark"
  >
    <rect x="1.5" y="1.5" width="25" height="25" rx="6" fill="#131722" stroke="#252C39" strokeWidth="1.2" />
    {/* Natural-language node (left) */}
    <circle cx="8" cy="14" r="2.75" stroke="#8B7CFF" strokeWidth="1.6" />
    {/* Relational table grid (right) */}
    <rect x="17" y="8.5" width="5.5" height="11" rx="1.2" stroke="#53D7E8" strokeWidth="1.4" />
    <line x1="17" y1="12.2" x2="22.5" y2="12.2" stroke="#53D7E8" strokeWidth="1.1" />
    <line x1="17" y1="15.8" x2="22.5" y2="15.8" stroke="#53D7E8" strokeWidth="1.1" />
    {/* Bridge arc */}
    <path d="M10.8 14H17M10.8 14C12.6 10.6 15.2 10.6 17 10.6" stroke="#F1F3F8" strokeWidth="1.35" strokeLinecap="round" />
  </svg>
);
