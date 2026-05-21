/** Standard Authicer IDP mount path and routes (all App B integrations). */

const MOUNT_PATH = '/auth/authicer';

const ROUTES = {
  mount: MOUNT_PATH,
  register: `${MOUNT_PATH}/register`,
  verify: `${MOUNT_PATH}/verify`,
  callback: `${MOUNT_PATH}/callback`,
  deviceVerifyStart: `${MOUNT_PATH}/device-verify-start`,
};

const SESSION_STATE_KEY = 'authicer_oauth_state';

module.exports = {
  MOUNT_PATH,
  ROUTES,
  SESSION_STATE_KEY,
};
