import axios from 'axios';
import { TokenResponse } from '@/types/auth';

export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001';

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request Interceptor: Inject Bearer Token & handle FormData Content-Type
api.interceptors.request.use(
  (config) => {
    const accessToken = localStorage.getItem('access_token');
    if (accessToken && config.headers) {
      if (typeof config.headers.set === 'function') {
        config.headers.set('Authorization', `Bearer ${accessToken}`);
      } else {
        config.headers.Authorization = `Bearer ${accessToken}`;
      }
    }

    // Crucial fix: When sending FormData (e.g. vehicle media uploads), remove Content-Type
    // so Axios and the browser automatically compute multipart/form-data with the correct boundary!
    if (config.data instanceof FormData) {
      if (config.headers) {
        if (typeof config.headers.delete === 'function') {
          config.headers.delete('Content-Type');
        } else {
          delete config.headers['Content-Type'];
        }
      }
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Response Interceptor: Automatic JWT Refresh on 401 with Queueing
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}> = [];

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else if (token) {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // Endpoints that should NEVER trigger refresh on 401 (preventing loops on unauthenticated actions)
    const isAuthEndpoint =
      originalRequest?.url?.includes('/api/v1/auth/login') ||
      originalRequest?.url?.includes('/api/v1/auth/refresh') ||
      originalRequest?.url?.includes('/api/v1/auth/register');

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !isAuthEndpoint
    ) {
      originalRequest._retry = true;

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({
            resolve: (token: string) => {
              if (originalRequest.headers) {
                if (typeof originalRequest.headers.set === 'function') {
                  originalRequest.headers.set('Authorization', `Bearer ${token}`);
                } else {
                  originalRequest.headers.Authorization = `Bearer ${token}`;
                }
              }
              resolve(api(originalRequest));
            },
            reject: (err: unknown) => {
              reject(err);
            },
          });
        });
      }

      isRefreshing = true;
      const refreshToken = localStorage.getItem('refresh_token');

      if (!refreshToken) {
        isRefreshing = false;
        processQueue(error, null);
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.dispatchEvent(new Event('auth:unauthorized'));
        return Promise.reject(error);
      }

      try {
        const { data } = await axios.post<TokenResponse>(
          `${API_BASE_URL}/api/v1/auth/refresh`,
          { refresh_token: refreshToken }
        );

        localStorage.setItem('access_token', data.access_token);
        localStorage.setItem('refresh_token', data.refresh_token);

        if (originalRequest.headers) {
          if (typeof originalRequest.headers.set === 'function') {
            originalRequest.headers.set('Authorization', `Bearer ${data.access_token}`);
          } else {
            originalRequest.headers.Authorization = `Bearer ${data.access_token}`;
          }
        }

        processQueue(null, data.access_token);
        isRefreshing = false;

        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        isRefreshing = false;
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        window.dispatchEvent(new Event('auth:unauthorized'));
        return Promise.reject(refreshError);
      }
    }

    return Promise.reject(error);
  }
);

const FIELD_LABELS: Record<string, string> = {
  scheduled_start: 'Date/heure de début prévue',
  scheduled_end: 'Date/heure de fin prévue',
  assigned_technician_id: 'Technicien assigné',
  vehicle_id: 'Véhicule',
  departure_time: 'Heure de départ',
  arrival_time: 'Heure d\'arrivée',
  actual_departure_time: 'Heure de départ réelle',
  actual_arrival_time: 'Heure d\'arrivée réelle',
  work_performed: 'Opérations réalisées',
  problem_description: 'Description de la panne',
  diagnosis: 'Diagnostic',
  root_cause: 'Cause racine',
  technical_result: 'Résultat technique',
  commissioning_decision: 'Décision de remise en service',
  metrological_conformity: 'Conformité métrologique',
  metrological_tests_data: 'Essais métrologiques',
  instructions: 'Instructions',
  customer_id: 'Client',
  equipment_id: 'Équipement',
  request_id: 'Demande d\'intervention',
  quote_id: 'Devis',
  unit_price: 'Prix unitaire',
  quantity: 'Quantité',
  travel_hours: 'Heures de trajet',
  work_hours: 'Heures de travail',
};

const translateFastApiMessage = (msg: string): string => {
  if (!msg) return 'Donnée invalide';
  if (msg.includes('Input should be a valid datetime or date')) {
    return 'Format de date ou heure invalide';
  }
  if (msg.includes('Field required')) {
    return 'Ce champ est obligatoire';
  }
  if (msg.includes('Input should be a valid integer')) {
    return 'Doit être un nombre entier valide';
  }
  if (msg.includes('Input should be a valid number')) {
    return 'Doit être un nombre valide';
  }
  if (msg.includes('Input should be a valid dictionary')) {
    return 'Format de données invalide';
  }
  if (msg.includes('Input should be a valid boolean')) {
    return 'Doit être un booléen (vrai/faux)';
  }
  if (msg.includes('Value error,')) {
    return msg.replace('Value error,', '').trim();
  }
  if (msg.includes('Input should be')) {
    return msg.replace('Input should be', 'Valeur attendue :');
  }
  return msg;
};

export const getApiErrorMessage = (err: any, fallback: string = 'Une erreur est survenue.'): string => {
  if (!err) return fallback;
  if (err.response) {
    // Licensing R2 refusals (402 read-only lockout, 403 unlicensed) carry their own explanatory message.
    const licenseReason = err.response.data?.error?.details?.reason;
    if (licenseReason === 'LICENSE_READ_ONLY_LOCKOUT' || licenseReason === 'LICENSE_REQUIRED') {
      return err.response.data.error.message;
    }
    if (err.response.status === 404) {
      return 'Ressource ou point d\'accès introuvable.';
    }
    if (err.response.status === 403) {
      return 'Action non autorisée. Vos privilèges sont insuffisants.';
    }
    if (err.response.status === 401) {
      return 'Session expirée. Veuillez vous reconnecter.';
    }
    const errData = err.response.data;
    if (typeof errData === 'string') return errData;
    if (errData?.error?.message) return errData.error.message;
    if (typeof errData?.detail === 'string') return errData.detail;
    if (errData?.detail?.message) return errData.detail.message;
    if (Array.isArray(errData?.detail) && errData.detail.length > 0) {
      const formattedErrors = errData.detail.map((d: any) => {
        const rawField = Array.isArray(d.loc) ? d.loc[d.loc.length - 1] : '';
        const fieldName = FIELD_LABELS[String(rawField)] || (rawField ? String(rawField) : '');
        const msg = translateFastApiMessage(d.msg || d.message || '');
        return fieldName ? `Champ « ${fieldName} » : ${msg}` : msg;
      });
      return formattedErrors.join(' | ');
    }
    if (err.response.status === 422) {
      return 'Données non conformes ou formulaire incomplet. Veuillez vérifier les champs saisis.';
    }
  }
  return err.message || fallback;
};

export const getAccessToken = (): string => {
  return localStorage.getItem('access_token') || localStorage.getItem('token') || '';
};

export const getAuthenticatedMediaUrl = (url?: string | null): string => {
  if (!url) return '';
  const token = getAccessToken();
  const separator = url.includes('?') ? '&' : '?';
  const fullUrl = url.startsWith('http')
    ? url
    : `${API_BASE_URL.replace(/\/+$/, '')}/${url.replace(/^\/+/, '')}`;
  return token ? `${fullUrl}${separator}token=${encodeURIComponent(token)}` : fullUrl;
};

