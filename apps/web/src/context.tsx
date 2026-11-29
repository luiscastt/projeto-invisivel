import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";
import { useApi } from "./api";
import type { City, State } from "./models";
const pilot: City = {
  code: "3205002",
  state_code: "32",
  name: "Serra",
  state_abbreviation: "ES",
  center: null,
};
function useWorkspace() {
  const [city, setCity] = useState<City>(pilot);
  const states = useApi<State[]>("/states");
  const cityList = useApi<City[]>(
    "/states/" + city.state_code + "/municipalities",
  );
  const activeCity = cityList.data?.find((c) => c.code === city.code) ?? city;
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    const handler = () => setOnline(navigator.onLine);
    window.addEventListener("online", handler);
    window.addEventListener("offline", handler);
    return () => {
      window.removeEventListener("online", handler);
      window.removeEventListener("offline", handler);
    };
  }, []);
  return {
    city: activeCity,
    setCity,
    states,
    online,
  };
}
const Context = createContext<ReturnType<typeof useWorkspace> | null>(null);
export function Provider({ children }: { children: ReactNode }) {
  const state = useWorkspace();
  return <Context.Provider value={state}>{children}</Context.Provider>;
}
export function useApp() {
  const c = useContext(Context);
  if (!c) throw Error("Contexto territorial ausente");
  return c;
}
