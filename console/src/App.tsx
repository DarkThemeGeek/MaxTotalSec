import { useEffect, useState } from "react";
import { loadSession, saveSession, setUnauthorizedHandler, type Session } from "./api";
import { Dashboard } from "./components/Dashboard";
import { Login } from "./components/Login";

export default function App() {
  const [session, setSession] = useState<Session | null>(() => loadSession());

  useEffect(() => {
    setUnauthorizedHandler(() => { saveSession(null); setSession(null); });
  }, []);

  if (!session) return <Login onLogin={(s) => { saveSession(s); setSession(s); }} />;
  return <Dashboard session={session} onLogout={() => { saveSession(null); setSession(null); }} />;
}
