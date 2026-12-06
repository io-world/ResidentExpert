// Who is signed in. The server holds the session; this just asks it.
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, type Me } from "./api";

type AuthState = { state: "loading" } | { state: "signed_out" } | { state: "signed_in"; me: Me };

const AuthContext = createContext<{ auth: AuthState; signedOut: () => void; signOut: () => void }>({
  auth: { state: "loading" },
  signedOut: () => {},
  signOut: () => {},
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [auth, setAuth] = useState<AuthState>({ state: "loading" });

  useEffect(() => {
    api.me().then(
      (me) => setAuth({ state: "signed_in", me }),
      () => setAuth({ state: "signed_out" }),
    );
  }, []);

  // Called when any request finds the session has ended.
  const signedOut = useCallback(() => setAuth({ state: "signed_out" }), []);

  const signOut = useCallback(() => {
    api.logout().then(
      ({ redirect }) => window.location.assign(redirect),
      () => setAuth({ state: "signed_out" }),
    );
  }, []);

  return <AuthContext.Provider value={{ auth, signedOut, signOut }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

/** The signed-in person. Only call inside pages shown after sign-in. */
export function useMe(): Me {
  const { auth } = useAuth();
  if (auth.state !== "signed_in") throw new Error("useMe used while signed out");
  return auth.me;
}

/** Load data for a page, and reload it on request. Ends the session view on a 401. */
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const { signedOut } = useAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    let current = true;
    setError(null);
    load().then(
      (result) => current && setData(result),
      (problem) => {
        if (!current) return;
        if (problem instanceof ApiError && problem.status === 401) signedOut();
        else setError(problem instanceof Error ? problem.message : "Something went wrong.");
      },
    );
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version]);

  return { data, error, reload: () => setVersion((v) => v + 1) };
}
