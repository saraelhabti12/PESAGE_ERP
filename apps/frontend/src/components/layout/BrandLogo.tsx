import React from 'react';

/**
 * PESAGE 2000 brand mark, derived from the original logo asset
 * (`/branding/pesage-2000-logo.png`) with its white background removed.
 *
 * - `full`   : scale symbol + "P€SAGE 2000" wordmark (original proportions).
 *              Light theme uses the original colours; dark theme uses the same
 *              artwork with the blue wordmark rendered light for contrast.
 * - `symbol` : the weighing-scale symbol only (used when the sidebar is collapsed).
 *
 * Theme switching is pure CSS (Tailwind `dark:` variant on the existing
 * `html.dark` class), so no extra state or re-render is required.
 */
interface BrandLogoProps {
  variant?: 'full' | 'symbol';
  className?: string;
}

export const BrandLogo: React.FC<BrandLogoProps> = ({ variant = 'full', className = '' }) => {
  if (variant === 'symbol') {
    return (
      <img
        src="/branding/pesage-2000-symbol.png"
        alt="Pesage 2000"
        draggable={false}
        className={`object-contain select-none ${className}`}
      />
    );
  }

  return (
    <>
      <img
        src="/branding/pesage-2000-logo-light.png"
        alt="Pesage 2000"
        draggable={false}
        className={`object-contain select-none dark:hidden ${className}`}
      />
      <img
        src="/branding/pesage-2000-logo-dark.png"
        alt="Pesage 2000"
        draggable={false}
        className={`object-contain select-none hidden dark:block ${className}`}
      />
    </>
  );
};
