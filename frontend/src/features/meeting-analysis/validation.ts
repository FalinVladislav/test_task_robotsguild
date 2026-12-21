export const EMPTY_TRANSCRIPT_MESSAGE = "Вставьте текст встречи. Поле не может быть пустым или содержать только пробелы.";

export function isBlankTranscript(text: string): boolean {
  return !/[^\p{White_Space}\p{Cf}\u001c-\u001f]/u.test(text);
}
