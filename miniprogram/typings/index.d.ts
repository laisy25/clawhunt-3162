interface WxToastOptions {
  title: string;
  icon?: 'success' | 'error' | 'none';
  duration?: number;
}

interface WxInputEvent {
  detail: { value?: string };
}

interface WxTapEvent<T = Record<string, string>> {
  currentTarget: { dataset: T };
}

declare const wx: {
  showToast(options: WxToastOptions): void;
  setNavigationBarTitle(options: { title: string }): void;
};

declare function App(options: Record<string, unknown>): void;
declare function Page(options: Record<string, unknown>): void;
declare function Component(options: Record<string, unknown>): void;
