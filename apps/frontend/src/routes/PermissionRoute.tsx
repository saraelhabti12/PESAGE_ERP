import React from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from '@/context/AuthContext';

/**
 * Blocks rendering of a page (and therefore its API calls) when the
 * authenticated user lacks the permission required by that route —
 * including when the URL is typed manually.
 *
 * This is a UI guard only: every protected API endpoint is still enforced by
 * the backend (`require_permission`).
 */
export const PermissionRoute: React.FC = () => {
  const { canAccess } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  if (canAccess(location.pathname)) {
    return <Outlet />;
  }

  return (
    <div className="max-w-xl mx-auto mt-12 p-8 rounded-2xl bg-app-surface border border-app-border shadow-sm text-center space-y-4">
      <div className="mx-auto w-12 h-12 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-400 flex items-center justify-center">
        <ShieldAlert className="w-6 h-6" />
      </div>
      <div className="space-y-1">
        <h2 className="text-base font-bold text-app-text-primary">Accès non autorisé</h2>
        <p className="text-xs text-app-text-muted leading-relaxed">
          Votre compte ne dispose pas des autorisations nécessaires pour consulter cette page.
          Contactez votre administrateur si vous pensez qu’il s’agit d’une erreur.
        </p>
      </div>
      <button
        onClick={() => navigate('/dashboard', { replace: true })}
        className="btn-primary px-4 py-2"
      >
        Retour au tableau de bord
      </button>
    </div>
  );
};
