import React from "react";

export const CampusPilotLogo: React.FC<{ className?: string }> = ({ className = "w-8 h-8" }) => (
  <svg
    viewBox="0 0 40 40"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    className={className}
    aria-label="CampusPilot AI Logo"
  >
    <rect width="40" height="40" rx="10" fill="url(#cp-grad)" />
    {/* Graduation Cap */}
    <path
      d="M20 9L7 15.5L20 22L33 15.5L20 9Z"
      fill="white"
      fillOpacity="0.95"
    />
    <path
      d="M12 18.5V24.5C12 26.8 15.6 29 20 29C24.4 29 28 26.8 28 24.5V18.5L20 22.5L12 18.5Z"
      fill="white"
      fillOpacity="0.75"
    />
    {/* AI Automation Node & Circuit Spark */}
    <circle cx="31.5" cy="24.5" r="3" fill="#34D399" stroke="#0B162C" strokeWidth="1.5" />
    <path d="M31.5 16.5V21.5" stroke="#93C5FD" strokeWidth="1.8" strokeLinecap="round" />
    <circle cx="20" cy="15.5" r="2" fill="#4F46E5" />
    <defs>
      <linearGradient id="cp-grad" x1="0" y1="0" x2="40" y2="40" gradientUnits="userSpaceOnUse">
        <stop stopColor="#4F46E5" />
        <stop offset="1" stopColor="#2563EB" />
      </linearGradient>
    </defs>
  </svg>
);
