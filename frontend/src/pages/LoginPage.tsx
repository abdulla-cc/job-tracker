import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { SignInCard } from "@/components/ui/sign-in-card";
import usePageTitle from "@/hooks/usePageTitle";

export default function LoginPage() {
  usePageTitle("Sign in");
  const { login, register, startDemo, loading, error } = useAuth();
  const navigate = useNavigate();

  const handleLogin = async (email: string, password: string) => {
    await login(email, password);
    navigate("/");
  };

  const handleRegister = async (email: string, password: string) => {
    await register(email, password);
    navigate("/");
  };

  const handleDemo = async () => {
    await startDemo();
    navigate("/");
  };

  return (
    <SignInCard
      mode="login"
      onLogin={handleLogin}
      onRegister={handleRegister}
      onDemo={handleDemo}
      loading={loading}
      error={error}
    />
  );
}
