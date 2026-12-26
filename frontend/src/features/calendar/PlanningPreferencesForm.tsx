import type { PlanningDiscipline, PlanningPreferences } from "../../types/planning";
import "./planningEvaluation.css";
const days = [
  "Lunes",
  "Martes",
  "Miércoles",
  "Jueves",
  "Viernes",
  "Sábado",
  "Domingo",
];
export const emptyPreferences = (): PlanningPreferences => ({
  availability_slots: days.map((_, weekday) => ({
    weekday,
    available_minutes: 0,
    max_sessions: 0,
  })),
  max_sessions_per_day: 0,
  max_sessions_per_week: 0,
  target_sessions_per_week: null,
  preferred_rest_days: [],
  preferred_long_run_day: null,
  preferred_long_bike_day: null,
  strength_sessions_per_week: 0,
});
export function PlanningPreferencesForm({
  value,
  onChange,
  disabled,
  disciplines=["swimming","cycling","running","strength"],
}: {
  value: PlanningPreferences;
  onChange(value: PlanningPreferences): void;
  disabled: boolean;
  disciplines?: PlanningDiscipline[];
}) {
  const slots = new Map(value.availability_slots.map((x) => [x.weekday, x]));
  const custom=value.discipline_sessions_per_week!=null;
  const labels:Record<PlanningDiscipline,string>={swimming:"Natación",cycling:"Ciclismo",running:"Carrera",strength:"Fuerza"};
  const setFrequencies=(frequencies:Partial<Record<PlanningDiscipline,number>>)=>onChange({...value,discipline_sessions_per_week:frequencies,target_sessions_per_week:Object.values(frequencies).reduce((a,b)=>a+(b??0),0),strength_sessions_per_week:frequencies.strength??0});
  const patch = (
    weekday: number,
    part: { available_minutes?: number; max_sessions?: number },
  ) => {
    const current = slots.get(weekday) ?? {
      weekday,
      available_minutes: 0,
      max_sessions: 0,
    };
    const next = { ...current, ...part };
    onChange({
      ...value,
      availability_slots: days.map((_, day) =>
        day === weekday
          ? next
          : (slots.get(day) ?? {
              weekday: day,
              available_minutes: 0,
              max_sessions: 0,
            }),
      ),
    });
  };
  const selectDay = (
    key: "preferred_long_run_day" | "preferred_long_bike_day",
    raw: string,
  ) => onChange({ ...value, [key]: raw === "" ? null : Number(raw) });
  return (
    <fieldset className="planning-preferences" disabled={disabled}>
      <legend>Disponibilidad y preferencias</legend>
      <label>Modo de planificación<select value={custom?"custom":"automatic"} onChange={event=>event.target.value==="automatic"?onChange({...value,discipline_sessions_per_week:null}):setFrequencies(Object.fromEntries(disciplines.map(sport=>[sport,sport==="strength"?value.strength_sessions_per_week:0])))}><option value="automatic">Automático</option><option value="custom">Frecuencias personalizadas</option></select></label>
      <p aria-live="polite"><strong>{custom
        ? `Reparto personalizado · ${value.target_sessions_per_week ?? 0} sesiones en total`
        : value.target_sessions_per_week == null
          ? "Total y reparto automáticos"
          : `${value.target_sessions_per_week} sesiones en total · reparto automático por disciplina`}</strong></p>
      {!custom && <p>El total incluye fuerza. Para fijar cuántas sesiones haces de cada deporte, elige Frecuencias personalizadas.</p>}
      <p>La frecuencia habitual incluye fuerza. Los máximos son límites obligatorios; el descanso y los días de largos son preferencias.</p>
      {custom&&<fieldset className="discipline-frequencies"><legend>Frecuencias habituales por disciplina</legend><div className="evaluation-grid">{disciplines.map(sport=><label key={sport} className={`frequency-sport frequency-sport--${sport}`}>{labels[sport]} habitual<input type="number" min="0" max={sport==="strength"?7:28} value={value.discipline_sessions_per_week?.[sport]??0} onChange={event=>setFrequencies({...value.discipline_sessions_per_week,[sport]:Number(event.target.value)})}/></label>)}</div><p>Total habitual: {value.target_sessions_per_week??0}. Se adapta al horizonte parcial y a las reglas de fase existentes; si no cabe, el preview debe explicar el conflicto.</p></fieldset>}
      <div className="availability-grid">
        <span className="sr-only">Días disponibles</span>
        {days.map((name, weekday) => {
          const slot = slots.get(weekday),
            enabled = Boolean(
              slot && slot.available_minutes > 0 && slot.max_sessions > 0,
            );
          return (
            <div className="availability-row" key={name}>
            <label>
              <input
                aria-label={`Disponibilidad ${name}`}
                type="checkbox"
                  checked={enabled}
                  onChange={(e) =>
                    patch(
                      weekday,
                      e.target.checked
                        ? { available_minutes: 60, max_sessions: 1 }
                        : { available_minutes: 0, max_sessions: 0 },
                    )
                  }
                />
                {name}
              </label>
              <label>
                Minutos
                <input
                  aria-label={`Minutos ${name}`}
                  type="number"
                  min="0"
                  max="1440"
                  value={slot?.available_minutes ?? 0}
                  onChange={(e) =>
                    patch(weekday, {
                      available_minutes: Number(e.target.value),
                      max_sessions:
                        Number(e.target.value) > 0
                          ? Math.max(slot?.max_sessions ?? 1, 1)
                          : 0,
                    })
                  }
                />
              </label>
              <label>
                Sesiones
                <input
                  aria-label={`Sesiones ${name}`}
                  type="number"
                  min="0"
                  max="4"
                  value={slot?.max_sessions ?? 0}
                  onChange={(e) =>
                    patch(weekday, { max_sessions: Number(e.target.value) })
                  }
                />
              </label>
            </div>
          );
        })}
      </div>
      <div className="planning-preferences__summary">
        <label>
          Máximo por día
          <input
            type="number"
            min="0"
            max="4"
            value={value.max_sessions_per_day}
            onChange={(e) =>
              onChange({
                ...value,
                max_sessions_per_day: Number(e.target.value),
              })
            }
          />
        </label>
        <label>
          Máximo de sesiones por semana
          <input
            type="number"
            min="0"
            max="28"
            value={value.max_sessions_per_week}
            onChange={(e) =>
              onChange({
                ...value,
                max_sessions_per_week: Number(e.target.value),
              })
            }
          />
        </label>
        <p>Máximo semanal: límite que nunca debe superar el planificador.</p>
        <label>
          Sesiones por semana
          <input type="number" min="1" max={Math.min(28, value.max_sessions_per_week)}
            readOnly={custom}
            value={value.target_sessions_per_week ?? ""}
            onChange={e => onChange({...value, target_sessions_per_week: e.target.value === "" ? null : Number(e.target.value)})} />
        </label>
        <p>Número habitual de sesiones que quieres que el plan genere. Si lo dejas vacío, se mantiene el cálculo anterior; no se registra una frecuencia elegida.</p>
        <label>
          Sesiones de fuerza
          <input
            readOnly={custom}
            type="number"
            min="0"
            max="7"
            value={value.strength_sessions_per_week}
            onChange={(e) =>
              onChange({
                ...value,
                strength_sessions_per_week: Number(e.target.value),
              })
            }
          />
        </label>
        <label>
          Día de tirada larga
          <select
            value={value.preferred_long_run_day ?? ""}
            onChange={(e) =>
              selectDay("preferred_long_run_day", e.target.value)
            }
          >
            <option value="">Sin preferencia</option>
            {days.map((x, i) => (
              <option value={i} key={x}>
                {x}
              </option>
            ))}
          </select>
        </label>
        <label>
          Día de bici larga
          <select
            value={value.preferred_long_bike_day ?? ""}
            onChange={(e) =>
              selectDay("preferred_long_bike_day", e.target.value)
            }
          >
            <option value="">Sin preferencia</option>
            {days.map((x, i) => (
              <option value={i} key={x}>
                {x}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div>
        <strong>Días preferidos de descanso</strong>
        {days.map((name, day) => (
          <label className="inline-check" key={name}>
            <input
              type="checkbox"
              checked={value.preferred_rest_days.includes(day)}
              onChange={(e) =>
                onChange({
                  ...value,
                  preferred_rest_days: e.target.checked
                    ? [...value.preferred_rest_days, day].sort()
                    : value.preferred_rest_days.filter((x) => x !== day),
                })
              }
            />
            {name}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
