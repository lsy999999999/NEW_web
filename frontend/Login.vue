<template>
  <form @submit.prevent="handleLogin">
    <div>
      <label>用户名</label>
      <input v-model="username" type="text" required />
    </div>
    <div>
      <label>密码</label>
      <input v-model="password" type="password" required />
    </div>
    <button type="submit">登录</button>
  </form>
</template>

<script>
export default {
  data() {
    return {
      username: "",
      password: ""
    };
  },
  methods: {
    async handleLogin() {
      const response = await axios.post("http://localhost:8000/login", {
        username: this.username,
        password: this.password
      });
      if (response.status === 200) {
        alert("登录成功！");
        localStorage.setItem("access_token", response.data.access_token);
      } else {
        alert("登录失败！");
      }
    }
  }
};
</script>
