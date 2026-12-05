/**
 * In a web browser, React Native's Alert.alert does nothing (react-native-web has no
 * native dialogs). Replace it with the browser's alert/confirm, so error messages and
 * the "Reject this action?" confirmation also work when the app runs in a phone browser.
 * Does nothing on Android/iOS (Expo Go).
 */

import { Alert, AlertButton, Platform } from 'react-native';

// The browser's window (not in React Native's TypeScript types, so read it via globalThis).
const window: any = (globalThis as any).window;

if (Platform.OS === 'web' && window) {
  Alert.alert = (title: string, message?: string, buttons?: AlertButton[]) => {
    const text = message ? `${title}\n\n${message}` : title;
    const choices = buttons ?? [];
    if (choices.length > 1) {
      // OK = the first non-cancel button, Cancel = the cancel button.
      const ok = choices.find((b) => b.style !== 'cancel') ?? choices[choices.length - 1];
      const cancel = choices.find((b) => b.style === 'cancel');
      (window.confirm(text) ? ok : cancel)?.onPress?.();
    } else {
      window.alert(text);
      choices[0]?.onPress?.();
    }
  };
}
