"""Интерфейс бота: ввод сообщений и вывод ответов."""

from agent import get_response


def main():
    print('ОбщеНет - учебный бот IT-поддержки общежития «Орбита».')
    print('Заявки сохраняются в локальной учебной очереди.')
    print('Используйте только вымышленные данные. Для подсказки введите /help.')

    while True:
        try:
            message = input('\nВы: ').strip()
        except (EOFError, KeyboardInterrupt):
            print('\nБот: До свидания!')
            break
        if message.lower() == '/help':
            print('Я помогаю с Wi-Fi, подключением по кабелю и заявками на ремонт в общежитии.\nНапиши вопрос своими словами, например «Как подключиться к Wi-Fi?»\n/help — показать эту подсказку\n/exit — выйти из бота')
            print('/report - показать сводку по обращениям')
            continue
        if message.lower() == '/exit':
            print('Бот: До свидания!')
            break

        print('Бот:', get_response(message))


if __name__ == '__main__':
    main()
