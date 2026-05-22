class AuthicerIdpError extends Error {
  constructor(code, message) {
    super(message);
    this.name = 'AuthicerIdpError';
    this.code = code;
  }
}

module.exports = { AuthicerIdpError };
