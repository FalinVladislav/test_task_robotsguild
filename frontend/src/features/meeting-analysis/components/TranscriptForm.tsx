import type { FormEvent, RefObject } from "react";
import type { ApiError } from "../api/meetingApi";
import { isBlankTranscript } from "../validation";
import styles from "./TranscriptForm.module.css";
import panelStyles from "./Panel.module.css";

type Props = {
  text: string; onChange: (value: string) => void; onExample: () => void;
  onSubmit: (event: FormEvent) => void; inputRef: RefObject<HTMLTextAreaElement | null>;
  count: number; max: number; loading: boolean; error: ApiError | null;
  validation: boolean; cooldown: number;
};
export default function TranscriptForm(p: Props) {
  const over = p.count > p.max;
  return <form className={panelStyles.panel} onSubmit={p.onSubmit} aria-busy={p.loading}>
    <div className={panelStyles.panelHeader}>
      <label htmlFor="transcript">Текст встречи</label>
      <button type="button" className={styles.linkButton} onClick={p.onExample} disabled={p.loading || !isBlankTranscript(p.text)}>Вставить пример <span aria-hidden="true">↗</span></button>
    </div>
    <textarea className={styles.transcript} id="transcript" ref={p.inputRef} value={p.text} onChange={e => p.onChange(e.target.value)}
      readOnly={p.loading} placeholder="Вставьте сюда расшифровку встречи…" aria-invalid={p.validation || over}
      aria-describedby="counter form-error" spellCheck={false}/>
    <div id="counter" className={over ? styles.over : styles.counter}>
      {over ? `Превышение на ${(p.count-p.max).toLocaleString("ru-RU")} симв.` : "Обычный текст"} 
      <span>{p.count.toLocaleString("ru-RU")} / {p.max.toLocaleString("ru-RU")}</span>
    </div>
    <div id="form-error" aria-live="polite">
      {p.error && <div className={styles.error} role="alert">{p.error.message}{p.cooldown > 0 && ` Повтор через ${p.cooldown} с.`}</div>}
    </div>
    <button className={styles.primary} type="submit" disabled={p.loading || p.cooldown > 0}>
      {p.loading ? <><span className={panelStyles.spinner} aria-hidden="true"/> Анализируем встречу…</> : <>{p.error && !p.validation ? "Повторить" : "Подвести итоги"} <span aria-hidden="true">↗</span></>}
    </button>
  </form>;
}
