import TranscriptForm from "../features/meeting-analysis/components/TranscriptForm";
import ResultPanel from "../features/meeting-analysis/components/ResultPanel";
import { useMeetingAnalysis } from "../features/meeting-analysis/hooks/useMeetingAnalysis";
import styles from "./App.module.css";

export default function App() {
  const { text, result, error, loading, cooldown, inputRef, resultRef, count, max,
    validation, changeText, insertExample, submit } = useMeetingAnalysis();
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div className={styles.brand}><span className={styles.mark} aria-hidden="true"><i/><i/><i/></span> Протокол</div>
        <span className={styles.headerText}>Анализ встреч</span>
      </header>
      <main className={styles.main}>
        <section className={styles.intro}>
          <h1>Итоги встречи.<br/><span>Всё по делу.</span></h1>
          <p>Вставьте текст разговора и получите краткое резюме<br className={styles.desktopBreak}/> с конкретными задачами, ответственными и сроками.</p>
        </section>
        <div className={styles.workspace}>
          <TranscriptForm text={text} onChange={changeText} onExample={insertExample}
            onSubmit={submit} inputRef={inputRef} count={count} max={max}
            loading={loading} error={error} validation={validation} cooldown={cooldown}/>
          <ResultPanel result={result} loading={loading} resultRef={resultRef}/>
        </div>
      </main>
      <footer className={styles.footer}><span>Протокол</span><span>Проверяйте результат перед использованием.</span></footer>
    </div>
  );
}
