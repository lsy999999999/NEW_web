<template>
  <div>
    <h2>欢迎！</h2>
    <p>请选择操作：</p>
    <button @click="goToRegister">注册</button>
    <button @click="goToLogin">登录</button>
  </div>
</template>

<script>
export default {
  methods: {
    goToRegister() {
      this.$router.push({ name: 'register' });
    },
    goToLogin() {
      this.$router.push({ name: 'login' });
    }
  }
};
</script>
