import type { RefObject } from "react";
import type { MeetingResult } from "../types/meeting";
import styles from "./ResultPanel.module.css";
import panelStyles from "./Panel.module.css";

export default function ResultPanel({ result, loading, resultRef }: {
  result: MeetingResult | null; loading: boolean; resultRef: RefObject<HTMLHeadingElement | null>;
}) {
  return <section className={panelStyles.panel + " " + styles.results} aria-busy={loading}>
    <div className={panelStyles.panelHeader + " " + styles.panelHeader}><h2 ref={resultRef} tabIndex={-1}>Итоги</h2>{result && <span className={styles.ready}><span/> Готово</span>}</div>
    {result ? <div className={styles.resultContent}>
      <p className={styles.srOnly} role="status">Анализ завершён. Задач: {result.tasks.length}.</p>
      <section><h3>Резюме встречи</h3><p className={styles.summary}>{result.summary}</p></section>
      <section className={styles.tasks}><h3>Задачи <span>{result.tasks.length}</span></h3>
        {result.tasks.length ? <ol>{result.tasks.map((task, index) => <li key={index}>
          <span className={styles.taskIndex}>{String(index + 1).padStart(2, "0")}</span>
          <div><p>{task.description}</p>{task.assignees.length > 0 && <div className={styles.meta}><span>Ответственные</span> {task.assignees.join(", ")}</div>}
          {task.deadline && <div className={styles.meta}><span>Срок</span> {task.deadline}</div>}</div>
        </li>)}</ol> : <p className={styles.emptyTasks}>По итогам встречи открытых задач нет.</p>}
      </section>
    </div> : <div className={styles.empty} role="status">
      {loading ? <><span className={panelStyles.spinner + " " + styles.largeSpinner} aria-hidden="true"/><h3>Анализируем встречу</h3><p>Выделяем договорённости и задачи из текста.</p></> :
      <><div className={styles.paperIcon} aria-hidden="true"><i/><i/><i/><i/></div><h3>Здесь появятся итоги</h3><p>Добавьте текст встречи и запустите анализ.</p></>}
    </div>}
  </section>;
}
