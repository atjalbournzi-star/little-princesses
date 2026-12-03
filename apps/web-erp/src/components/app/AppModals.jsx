// AppModals.jsx — Global Application Modals Container (ES Module)

import React from 'react';
import { Toast } from '../Toast.jsx';
import { LoginModal } from '../LoginModal.jsx';
import { UsersModal } from '../UsersModal.jsx';

export function AppModals({
  toast, loginModalOpen, setLoginModalOpen, usersModalOpen, setUsersModalOpen,
  currentUser, setCurrentUser, onLoginSuccess, showToast, setToast,
}) {
  return (
    <React.Fragment>
      <Toast toast={toast} onClose={() => setToast(null)} />
      <LoginModal
        isOpen={loginModalOpen}
        onClose={() => setLoginModalOpen(false)}
        onLoginSuccess={(user) => {
          if (onLoginSuccess) {
            onLoginSuccess(user);
            return;
          }
          setCurrentUser(user);
          showToast(`مرحباً بك ${user.full_name || user.username} 👤`);
        }}
        showToast={showToast}
      />
      <UsersModal
        isOpen={usersModalOpen}
        onClose={() => setUsersModalOpen(false)}
        showToast={showToast}
        currentRole={currentUser?.role}
      />
    </React.Fragment>
  );
}

export default AppModals;
