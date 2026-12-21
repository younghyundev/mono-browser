#pragma once

#include <algorithm>
#include <cstdlib>
#include <vector>
#include "include/cef_app.h"
#include "include/cef_task.h"
#include "include/cef_v8.h"

// Test helper only. One outstanding wake per main-frame context. The page
// supplies a relative deadline, never a system clock or a process handle.
// A superseded task keeps its slot for at most the requested 5 ms plus
// queue delay. Its JS token is inert. Reject new tasks until then so a
// page cannot flood the queue by repeatedly cancelling and scheduling.
class PaceWake final : public CefV8Handler, public CefTask {
 public:
  explicit PaceWake(CefRefPtr<CefV8Context> context) : context_(context) {}

  bool Execute(const CefString&, CefRefPtr<CefV8Value>,
               const CefV8ValueList& args, CefRefPtr<CefV8Value>& result,
               CefString&) override {
    result = CefV8Value::CreateBool(false);
    if (!context_ || callback_ || args.size() != 2 || !args[0]->IsDouble() ||
        !args[1]->IsFunction() ||
        !context_->IsSame(CefV8Context::GetCurrentContext()))
      return true;
    const double wait = args[0]->GetDoubleValue();
    if (!(wait >= 1 && wait <= 5)) return true;
    // Round to the nearest CEF millisecond. JS carries the fractional phase.
    const int delay = static_cast<int>(wait + 0.5);
    callback_ = args[1];
    if (!context_->GetTaskRunner()->PostDelayedTask(this, delay)) {
      callback_ = nullptr;
      return true;
    }
    result = CefV8Value::CreateBool(true);
    return true;
  }

  void Execute() override {
    auto callback = callback_;
    callback_ = nullptr;
    if (callback && context_ && context_->IsValid() && callback->IsValid())
      callback->ExecuteFunctionWithContext(context_, nullptr, {});
  }

  bool ReleaseContext(CefRefPtr<CefV8Context> context) {
    if (!context_->IsSame(context)) return false;
    callback_ = nullptr;
    context_ = nullptr;
    return true;
  }

 private:
  CefRefPtr<CefV8Context> context_;
  CefRefPtr<CefV8Value> callback_;
  IMPLEMENT_REFCOUNTING(PaceWake);
};

class PaceApp final : public CefApp, public CefRenderProcessHandler {
 public:
  CefRefPtr<CefRenderProcessHandler> GetRenderProcessHandler() override {
    return this;
  }

  void OnContextCreated(CefRefPtr<CefBrowser>, CefRefPtr<CefFrame> frame,
                        CefRefPtr<CefV8Context> context) override {
    if (!frame->IsMain() || !std::getenv("MONO_TEST_PROFILE")) return;
    CefRefPtr<PaceWake> wake = new PaceWake(context);
    wakes_.push_back(wake);
    context->GetGlobal()->SetValue(
        "__monoNativeWake", CefV8Value::CreateFunction("__monoNativeWake", wake),
        V8_PROPERTY_ATTRIBUTE_DONTENUM);
  }

  void OnContextReleased(CefRefPtr<CefBrowser>, CefRefPtr<CefFrame>,
                         CefRefPtr<CefV8Context> context) override {
    wakes_.erase(std::remove_if(wakes_.begin(), wakes_.end(),
        [&](const auto& wake) { return wake->ReleaseContext(context); }), wakes_.end());
  }

 private:
  std::vector<CefRefPtr<PaceWake>> wakes_;
  IMPLEMENT_REFCOUNTING(PaceApp);
};
