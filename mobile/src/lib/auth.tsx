import * as SecureStore from 'expo-secure-store';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import * as api from './api';
import type { User, UserRole } from './types';

/**
 * Oturum yönetimi.
 *
 * Token (sunucunun verdiği giriş anahtarı) SecureStore'da saklanır: Android'de Keystore,
 * iOS'ta Keychain ile şifrelenir. AsyncStorage düz dosyadır, token için uygun değildir.
 * Şifrenin kendisi telefonda HİÇBİR yerde saklanmaz; sadece giriş anında sunucuya gider.
 */
const TOKEN_KEY = 'neyapsam.token';
const USER_KEY = 'neyapsam.user'; // internet yokken de ad/rol bilinsin diye kopya

type AuthState =
  | { status: 'loading' }
  | { status: 'signedOut' }
  | { status: 'signedIn'; user: User };

interface AuthContextValue {
  state: AuthState;
  user: User | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (args: { email: string; password: string; displayName: string; role: UserRole }) => Promise<void>;
  signOut: () => Promise<void>;
  /** Bu hesabın tüm telefonlardaki oturumlarını kapatır (telefon kaybolursa diye) */
  signOutEverywhere: () => Promise<void>;
  deleteAccount: (password: string) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

async function clearStored() {
  await Promise.all([
    SecureStore.deleteItemAsync(TOKEN_KEY).catch(() => {}),
    SecureStore.deleteItemAsync(USER_KEY).catch(() => {}),
  ]);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' });

  const forgetSession = useCallback(async () => {
    api.setAuthToken(null);
    await clearStored();
    setState({ status: 'signedOut' });
  }, []);

  // Sunucu herhangi bir istekte "oturum geçersiz" derse otomatik çıkış
  useEffect(() => {
    api.setUnauthorizedHandler(() => {
      void forgetSession();
    });
    return () => api.setUnauthorizedHandler(null);
  }, [forgetSession]);

  // Uygulama açılınca: kayıtlı oturum var mı?
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [token, rawUser] = await Promise.all([
          SecureStore.getItemAsync(TOKEN_KEY),
          SecureStore.getItemAsync(USER_KEY),
        ]);
        if (!token || !rawUser) {
          if (!cancelled) setState({ status: 'signedOut' });
          return;
        }
        api.setAuthToken(token);
        // Önce kayıtlı bilgiyle hemen aç (internet yavaşsa bile bekletmeyelim)...
        if (!cancelled) setState({ status: 'signedIn', user: JSON.parse(rawUser) as User });
        // ...sonra sunucudan doğrula. 401 gelirse api.ts zaten çıkış yaptırır;
        // internet yoksa kayıtlı bilgiyle devam ederiz.
        const fresh = await api.fetchMe().catch(() => null);
        if (fresh && !cancelled) {
          setState({ status: 'signedIn', user: fresh });
          await SecureStore.setItemAsync(USER_KEY, JSON.stringify(fresh));
        }
      } catch {
        // Bozuk kayıt: temizle, yeniden giriş istensin
        await clearStored();
        if (!cancelled) setState({ status: 'signedOut' });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const startSession = useCallback(async (response: api.TokenResponse) => {
    await SecureStore.setItemAsync(TOKEN_KEY, response.access_token);
    await SecureStore.setItemAsync(USER_KEY, JSON.stringify(response.user));
    api.setAuthToken(response.access_token);
    setState({ status: 'signedIn', user: response.user });
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      user: state.status === 'signedIn' ? state.user : null,
      signIn: async (email, password) => startSession(await api.login(email.trim(), password)),
      signUp: async ({ email, password, displayName, role }) =>
        startSession(
          await api.register({ email: email.trim(), password, display_name: displayName.trim(), role }),
        ),
      signOut: forgetSession,
      signOutEverywhere: async () => {
        await api.logoutAllDevices();
        await forgetSession();
      },
      deleteAccount: async (password) => {
        await api.deleteAccount(password);
        await forgetSession();
      },
    }),
    [state, startSession, forgetSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth, AuthProvider içinde kullanılmalı');
  return ctx;
}
