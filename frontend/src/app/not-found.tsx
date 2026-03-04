export default function NotFound() {
  return (
    <div className="flex items-center justify-center min-h-screen bg-[#F5F5F7]">
      <div className="text-center">
        <h1 className="text-6xl font-bold text-gray-300">404</h1>
        <p className="text-gray-500 mt-2">页面不存在</p>
        <a href="/" className="text-primary text-sm mt-4 inline-block hover:underline">
          返回首页
        </a>
      </div>
    </div>
  );
}
