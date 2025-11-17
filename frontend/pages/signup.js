import { useState } from "react";
import Router from "next/router";

export default function Signup() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");

  const API = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const res = await fetch(`${API}/auth/signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password, full_name: fullName })
    });
    if (res.ok) {
      Router.push("/login");
    } else {
      const txt = await res.json();
      setError(txt.detail || "Signup failed");
    }
  };

  return (
    <div style={{ padding: 20 }}>
      <h2>Sign up</h2>
      <form onSubmit={handleSubmit}>
        <div><input placeholder="Full name" value={fullName} onChange={e=>setFullName(e.target.value)} /></div>
        <div><input placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} /></div>
        <div><input placeholder="Password" type="password" value={password} onChange={e=>setPassword(e.target.value)} /></div>
        <button type="submit">Sign up</button>
      </form>
      {error && <div style={{color:'red'}}>{error}</div>}
    </div>
  );
}
