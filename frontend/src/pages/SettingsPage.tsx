import React, { useEffect, useState } from 'react';
import { Check, KeyRound, Plus, Shield, Trash2, Users } from 'lucide-react';
import { apiRequest, formatDate } from '../lib/api';
import { useAuth } from '../lib/auth';
import { PageHeader } from '../components/ui/Badges';
import type { User } from '../types';

export function SettingsPage() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  const [users, setUsers] = useState<User[]>([]);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState('');
  const [pwErr, setPwErr] = useState('');

  const [newName, setNewName] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newUserPass, setNewUserPass] = useState('');
  const [newRole, setNewRole] = useState<'admin' | 'viewer'>('viewer');
  const [userMsg, setUserMsg] = useState('');
  const [userErr, setUserErr] = useState('');

  const loadUsers = () => {
    if (!isAdmin) return;
    apiRequest<User[]>('/api/auth/users').then(setUsers).catch(() => {});
  };

  useEffect(() => {
    loadUsers();
  }, [isAdmin]);

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg('');
    setPwErr('');
    try {
      await apiRequest('/api/auth/password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setPwMsg('Password updated successfully.');
      setCurrentPassword('');
      setNewPassword('');
    } catch (err: any) {
      setPwErr(err?.message || 'Could not update password.');
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setUserMsg('');
    setUserErr('');
    try {
      await apiRequest('/api/auth/users', {
        method: 'POST',
        body: JSON.stringify({
          name: newName,
          email: newEmail,
          password: newUserPass,
          role: newRole,
        }),
      });
      setUserMsg(`Added ${newEmail} (${newRole}).`);
      setNewName('');
      setNewEmail('');
      setNewUserPass('');
      loadUsers();
    } catch (err: any) {
      setUserErr(err?.message || 'Could not create user.');
    }
  };

  const handleDeleteUser = async (u: User) => {
    if (!window.confirm(`Remove user ${u.email}?`)) return;
    try {
      await apiRequest(`/api/auth/users/${u.id}`, { method: 'DELETE' });
      loadUsers();
    } catch (err: any) {
      setUserErr(err?.message || 'Could not delete user.');
    }
  };

  return (
    <div>
      <PageHeader
        title="Settings"
        subtitle="Manage your account security, team access, and ML advisor configuration."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Account & Password */}
        <div className="card p-6">
          <div className="mb-4 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
              <KeyRound className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Account &amp; Password</h2>
              <p className="text-xs text-slate-500">
                Signed in as {user?.email} ({user?.role})
              </p>
            </div>
          </div>

          <form onSubmit={handlePasswordChange} className="space-y-3.5">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Current Password
              </label>
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                New Password (min 6 characters)
              </label>
              <input
                type="password"
                required
                minLength={6}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="input"
              />
            </div>
            {pwErr && <p className="text-xs font-medium text-rose-600">{pwErr}</p>}
            {pwMsg && (
              <p className="flex items-center gap-1 text-xs font-medium text-emerald-600">
                <Check className="h-3.5 w-3.5" /> {pwMsg}
              </p>
            )}
            <button type="submit" className="btn-primary text-xs">
              Update Password
            </button>
          </form>
        </div>

        {/* Platform Configuration Overview */}
        <div className="card p-6">
          <div className="mb-4 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-analysis-50 text-analysis-600">
              <Shield className="h-4 w-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">Platform &amp; ML Defaults</h2>
              <p className="text-xs text-slate-500">Active guardrails and pipeline thresholds</p>
            </div>
          </div>
          <dl className="divide-y divide-slate-100 text-xs">
            <div className="flex justify-between py-2.5">
              <dt className="text-slate-500">Cold-start ML threshold</dt>
              <dd className="font-semibold text-slate-900">n &lt; 30 responses</dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-slate-500">Public submission rate limit</dt>
              <dd className="font-semibold text-slate-900">25 requests / min / IP</dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-slate-500">Default privacy mode</dt>
              <dd className="font-semibold text-emerald-700">Anonymous (no IP stored)</dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-slate-500">Multilingual sentiment hints</dt>
              <dd className="font-semibold text-slate-900">English + Arabic lexicon</dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-slate-500">Featurization split</dt>
              <dd className="font-semibold text-slate-900">Chronological (leakage-safe)</dd>
            </div>
          </dl>
        </div>

        {/* Team Access Management (Admin only) */}
        {isAdmin && (
          <div className="card p-6 lg:col-span-2">
            <div className="mb-4 flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violet-50 text-violet-600">
                <Users className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-slate-900">Admin &amp; Mentor Accounts</h2>
                <p className="text-xs text-slate-500">
                  Admins have full control; Mentors (viewers) have read-only analytics access.
                </p>
              </div>
            </div>

            <div className="grid gap-6 md:grid-cols-2">
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200/80 px-4">
                {users.map((u) => (
                  <div key={u.id} className="flex items-center justify-between py-3 text-xs">
                    <div>
                      <div className="font-semibold text-slate-900">{u.name}</div>
                      <div className="text-slate-500">
                        {u.email} · Added {formatDate(u.created_at)}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 font-semibold capitalize ${
                          u.role === 'admin'
                            ? 'bg-brand-50 text-brand-700'
                            : 'bg-analysis-50 text-analysis-700'
                        }`}
                      >
                        {u.role}
                      </span>
                      {u.id !== user?.id && (
                        <button
                          onClick={() => handleDeleteUser(u)}
                          title="Delete user"
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <form onSubmit={handleCreateUser} className="space-y-3 rounded-xl bg-slate-50 p-4">
                <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Add Team Member
                </div>
                <input
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  className="input py-2 text-xs"
                  placeholder="Full name"
                />
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  className="input py-2 text-xs"
                  placeholder="mentor@sdcvibe.com"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="password"
                    required
                    minLength={6}
                    value={newUserPass}
                    onChange={(e) => setNewUserPass(e.target.value)}
                    className="input py-2 text-xs"
                    placeholder="Temp password"
                  />
                  <select
                    value={newRole}
                    onChange={(e) => setNewRole(e.target.value as 'admin' | 'viewer')}
                    className="input py-2 text-xs"
                  >
                    <option value="viewer">Mentor (Viewer)</option>
                    <option value="admin">Admin</option>
                  </select>
                </div>
                {userErr && <p className="text-xs font-medium text-rose-600">{userErr}</p>}
                {userMsg && <p className="text-xs font-medium text-emerald-600">{userMsg}</p>}
                <button type="submit" className="btn-primary w-full py-2 text-xs">
                  <Plus className="h-3.5 w-3.5" /> Add User
                </button>
              </form>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
