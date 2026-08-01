// The product mark: a shield (protection) with a pulse/scan trace running
// through its center (active analysis) instead of a generic checkmark, so
// it reads as "scanning," not just "safe." Pure `currentColor` strokes so
// it inherits whatever text color/glow the call site applies -- see
// components/brand/logo.tsx.
export function ShieldMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" className={className}>
      <path
        d="M12 2.4 L19.5 5.6 V10.8 C19.5 16.1 16.4 19.7 12 21.6 C7.6 19.7 4.5 16.1 4.5 10.8 V5.6 Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path
        d="M6.5 12.4 H9.2 L10.4 9.6 L12.1 15.2 L13.4 11.6 L14.3 12.4 H17.5"
        stroke="currentColor"
        strokeWidth="1.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="6.5" cy="12.4" r="0.9" fill="currentColor" />
      <circle cx="17.5" cy="12.4" r="0.9" fill="currentColor" />
    </svg>
  );
}
