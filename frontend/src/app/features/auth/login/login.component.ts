import { ChangeDetectionStrategy, Component, inject, input, signal } from '@angular/core';
import { ReactiveFormsModule, FormBuilder, Validators } from '@angular/forms';
import { finalize } from 'rxjs';

import { AuthService } from '@core/auth/auth.service';
import { NavigationService } from '@core/services/navigation.service';
import { VersionService } from '@core/services/version.service';
import { ConfigurationService } from '@core/services/configuration.service';
import { AUTH_CONSTANTS } from '@core/constants/auth.constants';
import { APP_ROUTES } from '@core/constants/routes.constants';
import { ButtonComponent } from '@shared/components/button/button.component';
import { EnvironmentBadgeComponent } from '@shared/components/environment-badge/environment-badge.component';
import { VersionBadgeComponent } from '@shared/components/version-badge/version-badge.component';
import type { ApiError } from '@core/models/api-error.model';

/**
 * Guest-only route (see guestGuard) — rendered OUTSIDE ShellComponent
 * (no header/sidebar/footer chrome; see app.routes.ts), since a user
 * who isn't authenticated yet has nothing the shell's navigation would
 * meaningfully point at. Composes AuthService only — never reads
 * TokenService/UserContextService/SessionService directly, matching
 * "components don't access tokens directly."
 */
@Component({
  selector: 'app-login',
  standalone: true,
  imports: [ReactiveFormsModule, ButtonComponent, EnvironmentBadgeComponent, VersionBadgeComponent],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class LoginComponent {
  private readonly fb = inject(FormBuilder);
  private readonly auth = inject(AuthService);
  private readonly navigation = inject(NavigationService);
  protected readonly version = inject(VersionService);
  protected readonly config = inject(ConfigurationService);

  /** Bound automatically from the `?redirectTo=` query param — see app.config.ts's withComponentInputBinding(). Set by authGuard when it redirects an unauthenticated user here. */
  readonly redirectTo = input<string>();

  protected readonly submitting = this.auth.loading;
  protected readonly showPassword = signal(false);
  protected readonly submitError = signal<string | null>(null);

  protected readonly form = this.fb.nonNullable.group({
    usernameOrEmail: [
      '',
      [
        Validators.required,
        Validators.minLength(AUTH_CONSTANTS.usernameMinLength),
        Validators.maxLength(AUTH_CONSTANTS.usernameMaxLength),
      ],
    ],
    password: [
      '',
      [
        Validators.required,
        Validators.minLength(AUTH_CONSTANTS.passwordMinLength),
        Validators.maxLength(AUTH_CONSTANTS.passwordMaxLength),
      ],
    ],
    rememberMe: [true],
  });

  protected togglePasswordVisibility(): void {
    this.showPassword.update((visible) => !visible);
  }

  protected submit(): void {
    if (this.form.invalid || this.submitting()) {
      this.form.markAllAsTouched();
      return;
    }

    this.submitError.set(null);
    const { usernameOrEmail, password, rememberMe } = this.form.getRawValue();

    this.auth
      .login({ usernameOrEmail, password, rememberMe })
      .pipe(finalize(() => this.form.get('password')?.reset('')))
      .subscribe({
        next: () => this.navigation.navigateTo(this.redirectTo() || `/${APP_ROUTES.root}`),
        error: (error: ApiError) => this.submitError.set(this.messageFor(error)),
      });
  }

  private messageFor(error: ApiError): string {
    if (error.status === 401) {
      return 'Incorrect username/email or password.';
    }
    if (error.status === 0) {
      return 'Unable to reach the server. Check your connection and try again.';
    }
    return error.message || 'Something went wrong while signing in. Please try again.';
  }
}
