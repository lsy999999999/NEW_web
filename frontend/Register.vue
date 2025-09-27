<template>
  <form @submit.prevent="handleSubmit">
    <div>
      <label>用户名</label>
      <input v-model="username" type="text" required />
    </div>
    <div>
      <label>密码</label>
      <input v-model="password" type="password" required />
    </div>
    <div>
      <label>角色</label>
      <select v-model="role" required>
        <option value="student">学生</option>
        <option value="teacher">教师</option>
        <option value="admin">管理员</option>
      </select>
    </div>
    <button type="submit">注册</button>
  </form>
</template>

<script>
export default {
  data() {
    return {
      username: "",
      password: "",
      role: "student"
    };
  },
  methods: {
    async handleSubmit() {
      const response = await axios.post("http://localhost:8000/register", {
        username: this.username,
        password: this.password,
        role: this.role
      });
      if (response.status === 200) {
        alert("注册成功！");
      } else {
        alert("注册失败！");
      }
    }
  }
};
</script>
