app_name = "pcvm_core"
app_title = "Printechs Customer Value Management Core"
app_publisher = "Printechs"
app_description = "Foundation framework for a modular Customer Value Management platform for ERPNext"
app_email = "sakeer@printechs.com"
app_license = "mit"

add_to_apps_screen = [
	{
		"name": "pcvm_core",
		"logo": "/assets/pcvm_core/images/pcvm-icon.svg",
		"title": "PCVM Core",
		"route": "/app/pcvm-core",
	}
]

after_install = "pcvm_core.install.after_install"
after_migrate = "pcvm_core.install.after_migrate"

doc_events = {
	"POS Invoice": {
		"on_submit": "pcvm_core.pcvm_wallet.services.wallet_pos_integration.process_pos_invoice_wallet",
		"on_cancel": "pcvm_core.pcvm_wallet.services.wallet_pos_integration.cancel_pos_invoice_wallet",
	},
}

scheduler_events = {
	"cron": {
		"*/5 * * * *": [
			"pcvm_core.pcvm_core.tasks.process_notification_queue",
			"pcvm_core.pcvm_wallet.services.wallet_hold_service.expire_wallet_holds",
		],
		"0 * * * *": [
			"pcvm_core.pcvm_core.tasks.system_health_check",
		],
	},
	"daily": [
		"pcvm_core.pcvm_core.tasks.cleanup_old_api_logs",
		"pcvm_core.pcvm_wallet.services.wallet_service.wallet_expiry_check",
	],
}
