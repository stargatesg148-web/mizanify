import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Lock, Mail, Eye, EyeOff, Shield, Building2 } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Input } from '../../components/ui/Input';
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from '../../components/ui/Card';
import { useAuth } from '../../contexts/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { clsx } from 'clsx';

const loginSchema = z.object({
  email: z.string().email('Invalid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { login, loading } = useAuth();
  const { t, locale } = useLanguage();
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');

  const { register, handleSubmit, formState: { errors } } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: '',
      password: '',
    },
  });

  const onSubmit = async (data: LoginForm) => {
    setError('');
    try {
      await login(data.email, data.password);
    } catch (err: any) {
      setError(err.response?.data?.detail || t('invalidCredentials'));
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-secondary-50" dir={locale === 'ar' ? 'rtl' : 'ltr'}>
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="flex items-center justify-center gap-2 mb-8">
          <div className="w-12 h-12 rounded-xl bg-primary-600 flex items-center justify-center">
            <span className="text-white font-bold text-2xl">M</span>
          </div>
          <span className="font-bold text-2xl text-secondary-900">MIZANIFY</span>
        </div>

        <Card className="shadow-lg">
          <CardHeader className="text-center">
            <CardTitle className="text-2xl">{t('loginTitle')}</CardTitle>
            <CardDescription>{t('loginSubtitle')}</CardDescription>
          </CardHeader>
          <CardContent>
            {error && (
              <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm" role="alert">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
              <Input
                label={t('email')}
                type="email"
                placeholder="user@example.com"
                autoComplete="email"
                leftIcon={<Mail className="w-5 h-5 text-secondary-400" />}
                error={errors.email?.message}
                {...register('email')}
              />

              <Input
                label={t('password')}
                type={showPassword ? 'text' : 'password'}
                placeholder="••••••••"
                autoComplete="current-password"
                leftIcon={<Lock className="w-5 h-5 text-secondary-400" />}
                rightIcon={
                  <button
                    type="button"
                    className="text-secondary-400 hover:text-secondary-600"
                    onClick={() => setShowPassword(!showPassword)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                  </button>
                }
                error={errors.password?.message}
                {...register('password')}
              />

              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" className="w-4 h-4 rounded border-secondary-300 text-primary-600 focus:ring-primary-500" />
                  <span className="text-sm text-secondary-600">{t('rememberMe')}</span>
                </label>
                <a href="#" className="text-sm text-primary-600 hover:text-primary-700">
                  {t('forgotPassword')}
                </a>
              </div>

              <Button
                type="submit"
                className="w-full"
                size="lg"
                loading={loading}
              >
                {t('loginButton')}
              </Button>
            </form>

            <div className="mt-6 pt-6 border-t border-secondary-200">
              <p className="text-center text-sm text-secondary-500">
                {t('appName')} v1.0.0
              </p>
            </div>
          </CardContent>
        </Card>

        {/* Features */}
        <div className="mt-8 grid grid-cols-3 gap-4 text-center">
          <div className="p-4 bg-white rounded-xl border border-secondary-200">
            <Shield className="w-6 h-6 mx-auto text-primary-600 mb-2" />
            <p className="text-xs text-secondary-600">Secure</p>
          </div>
          <div className="p-4 bg-white rounded-xl border border-secondary-200">
            <Building2 className="w-6 h-6 mx-auto text-primary-600 mb-2" />
            <p className="text-xs text-secondary-600">Organized</p>
          </div>
          <div className="p-4 bg-white rounded-xl border border-secondary-200">
            <Lock className="w-6 h-6 mx-auto text-primary-600 mb-2" />
            <p className="text-xs text-secondary-600">Private</p>
          </div>
        </div>
      </div>
    </div>
  );
}