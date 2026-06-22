/**
 * Утилиты для работы с российскими номерами телефона.
 * Формат хранения и отправки на бэкенд: +7XXXXXXXXXX (11 цифр).
 * Формат отображения пользователю: +7 (XXX) XXX-XX-XX.
 */

function onlyDigits(s: string): string {
  return s.replace(/\D/g, '');
}

function extractSubscriberDigits(input: string): string {
  let digits = onlyDigits(input);
  if (digits.startsWith('8') || digits.startsWith('7')) {
    digits = digits.slice(1);
  }
  return digits.slice(0, 10);
}

/** Форматирует пользовательский ввод как +7 (XXX) XXX-XX-XX. */
export function formatPhoneRu(input: string): string {
  const d = extractSubscriberDigits(input);
  if (d.length === 0) return '+7 ';
  let out = '+7 (' + d.slice(0, 3);
  if (d.length >= 3) out += ')';
  if (d.length > 3) out += ' ' + d.slice(3, 6);
  if (d.length > 6) out += '-' + d.slice(6, 8);
  if (d.length > 8) out += '-' + d.slice(8, 10);
  return out;
}

/** Приводит к E.164 для отправки на backend: +7XXXXXXXXXX. */
export function normalizePhoneRu(input: string): string {
  const d = extractSubscriberDigits(input);
  return '+7' + d;
}

/** True если номер валиден: ровно 10 цифр абонента. */
export function isValidRuPhone(input: string): boolean {
  return extractSubscriberDigits(input).length === 10;
}
