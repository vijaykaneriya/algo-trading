/** Envelope every successful backend response is expected to conform to. */
export interface ApiResponse<T> {
  data: T;
  message?: string;
  timestamp?: string;
}
