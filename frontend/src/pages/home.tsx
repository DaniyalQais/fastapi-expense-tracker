import { Button } from '@/components/ui/button';
import { useNavigate } from 'react-router-dom';

export function Home() {
  const navigate = useNavigate();
  
  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100 dark:bg-gray-900 p-4">
      <h1 className="text-3xl font-bold mb-6">Welcome to Expense Tracker</h1>
      <div className="flex gap-4">
        <Button onClick={() => navigate('/login')}>Login</Button>
        <Button variant="outline" onClick={() => navigate('/register')}>
          Register
        </Button>
      </div>
    </div>
  );
}

export default Home;
