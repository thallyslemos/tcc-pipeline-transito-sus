"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";

import { ordenarOpcoesFilter, type FilterOption } from "@/lib/url/recorte";

interface Props {
  id: string;
  label: string;
  value: string;
  options: FilterOption[];
  placeholder?: string;
  onChange: (value: string) => void;
  onSearch?: (term: string) => Promise<FilterOption[]>;
}

export default function FilterCombobox({
  id,
  label,
  value,
  options,
  placeholder = "Todos",
  onChange,
  onSearch,
}: Props) {
  const [selectedOption, setSelectedOption] = useState<FilterOption | null>(null);
  const sorted = useMemo(() => {
    const list =
      selectedOption && selectedOption.value === value && !options.some((o) => o.value === value)
        ? [...options, selectedOption]
        : options;
    return ordenarOpcoesFilter(list);
  }, [options, selectedOption, value]);
  const selected = sorted.find((o) => o.value === value);
  const [search, setSearch] = useState(selected?.label ?? "");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<FilterOption[]>(sorted);
  const [searching, setSearching] = useState(false);
  const [destacado, setDestacado] = useState(-1);
  const ref = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const searchVersion = useRef(0);

  const cancelSearch = useCallback(() => {
    searchVersion.current += 1;
    if (debounceRef.current !== null) clearTimeout(debounceRef.current);
  }, []);

  useEffect(() => cancelSearch, [cancelSearch]);

  useEffect(() => {
    if (selected?.label) {
      setSearch(selected.label);
    } else if (!value) {
      setSearch("");
      setSelectedOption(null);
    }
  }, [selected?.label, value]);

  useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  const filtrarLocal = useCallback(
    (term: string) => {
      const t = term.trim().toLowerCase();
      if (!t) {
        setResults(sorted);
        return;
      }
      setResults(sorted.filter((o) => o.label.toLowerCase().includes(t) || o.value.toLowerCase().includes(t)));
    },
    [sorted]
  );

  const doSearch = useCallback(
    (term: string) => {
      cancelSearch();
      setDestacado(-1);
      if (!onSearch || !term.trim()) {
        setSearching(false);
        filtrarLocal(term);
        return;
      }
      const version = searchVersion.current;
      setSearching(true);
      setResults([]);
      debounceRef.current = setTimeout(() => {
        onSearch(term)
          .then((remote) => {
            if (version === searchVersion.current) setResults(ordenarOpcoesFilter(remote));
          })
          .catch(() => {
            if (version === searchVersion.current) filtrarLocal(term);
          })
          .finally(() => {
            if (version === searchVersion.current) setSearching(false);
          });
      }, 250);
    },
    [cancelSearch, filtrarLocal, onSearch]
  );

  const selecionar = (opt: FilterOption | null) => {
    cancelSearch();
    setSearching(false);
    if (!opt || opt.value === "") {
      setSelectedOption(null);
      onChange("");
      setSearch("");
    } else {
      setSelectedOption(opt);
      onChange(opt.value);
      setSearch(opt.label);
    }
    setOpen(false);
    setDestacado(-1);
  };

  return (
    <div ref={ref} className="relative flex min-w-[140px] flex-col gap-1">
      <label htmlFor={id} className="text-[11px] font-medium uppercase tracking-wider" style={{ color: "var(--ink-2)" }}>
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          type="text"
          value={search}
          placeholder={placeholder}
          className="h-9 w-full rounded-lg px-2.5 pr-8 text-sm focus:outline-none focus:ring-2"
          style={{
            backgroundColor: "var(--surface)",
            border: "1px solid var(--border)",
            color: "var(--ink)",
            ["--tw-ring-color" as string]: "var(--brand)",
          }}
          onFocus={() => {
            setOpen(true);
            doSearch(search);
          }}
          onChange={(e) => {
            const term = e.target.value;
            setSearch(term);
            setOpen(true);
            setDestacado(-1);
            if (!term) {
              selecionar(null);
              return;
            }
            doSearch(term);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown" || e.key === "ArrowUp") {
              e.preventDefault();
              if (!open) {
                setOpen(true);
                doSearch(search);
                return;
              }
              const count = results.length + 1;
              setDestacado((i) => e.key === "ArrowDown" ? (i + 1) % count : (i <= 0 ? count - 1 : i - 1));
            } else if (e.key === "Enter" && open && destacado >= 0) {
              e.preventDefault();
              if (destacado === 0) selecionar(null);
              else if (destacado <= results.length) selecionar(results[destacado - 1]);
            } else if (e.key === "Escape") {
              setOpen(false);
              setSearch(selected?.label ?? "");
            }
          }}
          onBlur={() => setOpen(false)}
          role="combobox"
          aria-expanded={open}
          aria-controls={open ? `${id}-listbox-options` : undefined}
          aria-autocomplete="list"
          aria-activedescendant={
            open && destacado >= 0 && destacado <= results.length
              ? `${id}-option-${destacado}`
              : undefined
          }
        />
        <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4" style={{ color: "var(--ink-2)" }} />
      </div>
      {open && (
        <div
          className="absolute top-full z-50 mt-1 max-h-64 w-full overflow-y-auto rounded-lg py-1 shadow-lg"
          style={{ backgroundColor: "var(--surface)", border: "1px solid var(--border)" }}
        >
          <ul id={`${id}-listbox-options`} role="listbox" aria-label={label} aria-busy={searching}>
            <li
              id={`${id}-option-0`}
              role="option"
              aria-selected={destacado === 0}
              className="cursor-pointer px-3 py-2 text-sm"
              style={{ color: "var(--ink-2)", backgroundColor: destacado === 0 ? "var(--brand-soft)" : undefined }}
              onMouseEnter={() => setDestacado(0)}
              onMouseDown={(e) => {
                e.preventDefault();
                selecionar(null);
              }}
            >
              {placeholder}
            </li>
            {results.map((opt, i) => (
              <li
                id={`${id}-option-${i + 1}`}
                key={`${opt.value}-${i}`}
                role="option"
                aria-selected={i + 1 === destacado}
                className="cursor-pointer px-3 py-2 text-sm transition-colors"
                style={{
                  color: "var(--ink)",
                  backgroundColor: i + 1 === destacado ? "var(--brand-soft)" : "transparent",
                }}
                onMouseEnter={() => setDestacado(i + 1)}
                onMouseDown={(e) => {
                  e.preventDefault();
                  selecionar(opt);
                }}
              >
                {opt.label}
              </li>
            ))}
          </ul>
          {(searching || (search.trim() && results.length === 0)) && (
            <div role="status" className="px-3 py-2 text-sm" style={{ color: "var(--ink-2)" }}>
              {searching ? "Buscando..." : "Nenhum resultado"}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
