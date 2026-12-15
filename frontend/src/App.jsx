import { useState, useEffect } from "react";
import api from "./services/api";
import "./App.css";

function App() {
  const [users, setUsers] = useState([]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");

  const fetchUsers = async () => {
    try {
      const response = await api.get("/users/");
      setUsers(response.data);
    } catch (error) {
      setMessage("Failed to fetch users");
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const createUser = async (event) => {
    event.preventDefault();

    try {
      await api.post("/users/", { name, email });
      setName("");
      setEmail("");
      setMessage("User created successfully!");
      fetchUsers();
    } catch (error) {
      setMessage(error.response?.data?.detail || "Failed to create user");
    }
  };

  return (
    <div>
      <h1>Growwise</h1>
      <h2>Create User</h2>

      <form onSubmit={createUser}>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Enter name"
          required
        />

        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Enter email"
          required
        />

        <button type="submit">Create User</button>
      </form>

      <p>{message}</p>

      <h2>Registered Users</h2>
      {users.map((user) => (
        <div key={user.id}>
          <p>
            {user.name} — {user.email}
          </p>
        </div>
      ))}
    </div>
  );
}

export default App;
